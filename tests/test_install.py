"""Installer tests use temporary synthetic packages; never touch installed skills."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

TEMPLATE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TEMPLATE))
from install_skills import install, SKILLS, SHARED_FILES
from verify_package import verify_package


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temporary=TemporaryDirectory(prefix='diana-public-install-test-')
        self.addCleanup(self.temporary.cleanup)
        self.base=Path(self.temporary.name);self.package=self.base/'package';self.dest=self.base/'custom-home'/'skills'
        for name in SKILLS:
            self.put(self.package/'current/skills'/name/'SKILL.md',f'Synthetic {name}\n')
        self.put(self.package/'current/pipeline/release.json',json.dumps({'format':'diana.pipeline.release'}))
        self.put(self.package/'current/pipeline/diana.py','# synthetic pipeline\n')
        for name in SHARED_FILES:self.put(self.package/'current'/name,f'Synthetic shared {name}\n')
        for name in ('install_skills.py','verify_package.py'):shutil.copy2(TEMPLATE/name,self.package/name)
        self.manifest()

    @staticmethod
    def put(path,text):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf-8')

    def manifest(self):
        rows=[]
        for path in sorted(self.package.rglob('*')):
            if path.is_file() and path.name!='manifest.json':
                data=path.read_bytes();rows.append({'path':path.relative_to(self.package).as_posix(),
                    'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        self.put(self.package/'manifest.json',json.dumps({'release':'synthetic-test','files':rows},indent=2))

    def install(self,**kwargs):
        with redirect_stdout(io.StringIO()):return install(self.package,self.dest,**kwargs)

    def test_shared_files_seven_skills_and_pipeline_are_installed_at_required_relative_paths(self):
        self.assertIsNone(self.install())
        for name in SKILLS:
            self.assertEqual((self.dest/name/'SKILL.md').read_bytes(),(self.package/'current/skills'/name/'SKILL.md').read_bytes())
        for name in SHARED_FILES:
            self.assertEqual((self.dest.parent/name).read_bytes(),(self.package/'current'/name).read_bytes())
        self.assertEqual((self.dest.parent/'pipeline/diana.py').read_bytes(),(self.package/'current/pipeline/diana.py').read_bytes())
        self.assertFalse((self.dest.parent/'diana-skill-backups').exists())

    def test_reinstall_is_idempotent_without_backup_or_rewrite(self):
        self.install();targets=[self.dest.parent/name for name in SHARED_FILES]
        before={str(p):p.stat().st_mtime_ns for p in targets}
        self.assertIsNone(self.install())
        self.assertEqual(before,{str(p):p.stat().st_mtime_ns for p in targets})
        self.assertFalse((self.dest.parent/'diana-skill-backups').exists())

    def test_changed_components_require_replace_and_old_files_are_backed_up(self):
        self.install()
        targets=[self.dest/SKILLS[0]/'SKILL.md',self.dest.parent/'pipeline/diana.py',self.dest.parent/'CORE_RULES.md']
        for path in targets:self.put(path,'Old local component\n')
        with self.assertRaisesRegex(ValueError,'--replace'):self.install()
        backup=self.install(replace=True)
        self.assertIsNotNone(backup)
        for target in targets:
            relative=target.relative_to(self.dest) if target.is_relative_to(self.dest) else target.relative_to(self.dest.parent)
            self.assertEqual((backup/relative).read_text(encoding='utf-8'),'Old local component\n')
        self.assertEqual((self.dest.parent/'CORE_RULES.md').read_bytes(),(self.package/'current/CORE_RULES.md').read_bytes())

    def test_unrelated_pipeline_is_rejected_even_with_replace(self):
        self.put(self.dest.parent/'pipeline/important.txt','Unrelated project')
        with self.assertRaisesRegex(ValueError,'unrelated pipeline'):self.install(replace=True)
        self.assertEqual((self.dest.parent/'pipeline/important.txt').read_text(),'Unrelated project')
        self.assertFalse(self.dest.exists())

    def test_tampered_or_unlisted_package_files_fail_before_install(self):
        self.put(self.package/'current/CORE_RULES.md','Tampered shared rules')
        with self.assertRaisesRegex(ValueError,'File mismatch'):self.install()
        self.assertFalse(self.dest.parent.exists())
        self.manifest();self.put(self.package/'private-note.txt','Unlisted file')
        with self.assertRaisesRegex(ValueError,'Unlisted file'):self.install()
        self.assertFalse(self.dest.parent.exists())

    def test_missing_shared_file_fails_even_if_manifest_is_recomputed(self):
        (self.package/'current/SYMBOLS.md').unlink();self.manifest()
        with self.assertRaisesRegex(ValueError,'Missing package component'):self.install()
        self.assertFalse(self.dest.parent.exists())

    def test_dry_run_writes_nothing_and_custom_destination_cli_works(self):
        result=subprocess.run([sys.executable,'-B',str(self.package/'install_skills.py'),'--dest',str(self.dest),'--dry-run'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertIn('Dry run',result.stdout)
        self.assertFalse(self.dest.parent.exists())
        result=subprocess.run([sys.executable,'-B',str(self.package/'install_skills.py'),'--dest',str(self.dest)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertTrue((self.dest.parent/'SYMBOLS.md').is_file())

    def test_failed_replacement_restores_existing_directories_and_shared_files(self):
        self.install()
        old_targets=[self.dest/SKILLS[0]/'SKILL.md',self.dest.parent/'pipeline/diana.py',self.dest.parent/'CORE_RULES.md']
        for path in old_targets:self.put(path,'Recover this old content\n')
        real_rename=Path.rename
        def fail_rule_placement(path,target):
            if path.name=='CORE_RULES.md' and path.parent.name.startswith('diana-install-'):
                raise OSError('Injected placement failure')
            return real_rename(path,target)
        with patch.object(Path,'rename',fail_rule_placement),self.assertRaisesRegex(OSError,'Injected'):
            self.install(replace=True)
        for path in old_targets:self.assertEqual(path.read_text(encoding='utf-8'),'Recover this old content\n')
        self.assertFalse(list(self.dest.parent.glob('diana-install-*')))
        for name in SKILLS:self.assertTrue((self.dest/name/'SKILL.md').is_file())

    def test_manifest_rejects_duplicate_keys_paths_and_path_escape(self):
        manifest=self.package/'manifest.json';original=manifest.read_text(encoding='utf-8')
        self.put(manifest,'{"files": [], "files": []}')
        with self.assertRaisesRegex(ValueError,'Duplicate JSON key'):verify_package(self.package)
        for altered in ('../outside.txt','/outside.txt','current/../outside.txt'):
            data=json.loads(original);data['files'][0]['path']=altered;self.put(manifest,json.dumps(data))
            with self.subTest(path=altered),self.assertRaisesRegex(ValueError,'Unsafe'):verify_package(self.package)
        data=json.loads(original);data['files'].append(data['files'][0]);self.put(manifest,json.dumps(data))
        with self.assertRaisesRegex(ValueError,'Duplicate manifest path'):verify_package(self.package)

if __name__=='__main__':unittest.main()

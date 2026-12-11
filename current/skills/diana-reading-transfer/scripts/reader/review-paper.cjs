const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { parseArgs } = require('node:util');

const usage = 'node review-paper.cjs --reader HTML --data JSON --output NEWDIR [--focus CARD_ID] [--playwright PATH] [--edge PATH]';
const parts = ['background', 'methods', 'results', 'discussion'];

function writeJSON(output, name, value) {
    fs.writeFileSync(path.join(output, name + '.json'), JSON.stringify(value, null, 2) + '\n');
}

function inspectDetails(card, stories = new Map()) {
    const expressions = new Set();
    const displays = [{ text: card.semantic_front, groups: [], equation_refs: card.equation_refs }];
    let rows = 0;

    function visitGroup(group, parents) {
        if (group.calculation?.expression) expressions.add(group.calculation.expression);
        displays.push({ text: group.label, groups: parents, equation_refs: group.equation_refs });
        const groups = [...parents, group.id];
        for (const row of [...(group.rows || []), ...(group.shared_settings || [])]) {
            rows++;
            displays.push({ text: row.expression, groups, equation_refs: row.equation_refs });
            for (const child of row.reading_groups || []) visitGroup(child, groups);
        }
        for (const child of group.children || []) visitGroup(child, groups);
    }

    for (const group of card.details || []) visitGroup(group, []);
    for (const display of displays) for (const ref of display.equation_refs || []) {
        const step = stories.get(ref.story_id)?.steps.find(item => item.id === ref.step_id);
        if (step) return { card, rows, expression: step.expression, groups: display.groups,
            hasDisplay: true, equationRef: ref };
    }
    const ordered = [...expressions].sort((left, right) => right.length - left.length);
    for (const expression of ordered) {
        const display = displays.find(item => item.text?.includes(expression));
        if (display) return { card, rows, expression, groups: display.groups, hasDisplay: true };
    }
    return { card, rows, expression: ordered[0] || null, groups: [] };
}

function selectFocus(data, id) {
    const stories = new Map((data.equation_stories || []).map(story => [story.id, story]));
    if (id) {
        const card = data.cards.find(item => item.id === id);
        assert(card, `Unknown Focus card: ${id}`);
        return inspectDetails(card, stories);
    }
    return data.cards.map(card => inspectDetails(card, stories)).sort((left, right) =>
        Number(!!right.hasDisplay) - Number(!!left.hasDisplay) ||
        (right.expression?.length || 0) - (left.expression?.length || 0) ||
        right.rows - left.rows || (right.card.details?.length || 0) - (left.card.details?.length || 0) ||
        (left.card.id < right.card.id ? -1 : 1))[0];
}

function playwrightModule(options) {
    try {
        return require('playwright');
    } catch (error) {
        const supplied = options.playwright || process.env.DIANA_PLAYWRIGHT_PATH;
        if (error.code !== 'MODULE_NOT_FOUND' || !supplied) {
            throw new Error('Load Playwright from this environment or supply --playwright PATH.', { cause: error });
        }
        return require(path.resolve(supplied));
    }
}

async function openFocus(page, data, card) {
    const search = page.getByRole('textbox', { name: 'Search cards or claims' });
    await search.fill(card.title);
    const result = page.getByRole('dialog', { name: 'Search results' })
        .getByRole('button', { name: card.title, exact: true });
    // A title can be shared across distinct cards. Match the reader's result order.
    const query = card.title.trim().toLowerCase();
    const matches = new Set();
    for (const claim of data.claims) {
        if (`${claim.id} ${claim.original}`.toLowerCase().includes(query)) {
            for (const id of claim.card_ids) matches.add(id);
        }
    }
    for (const item of data.cards) {
        if (`${item.title} ${item.natural}`.toLowerCase().includes(query)) matches.add(item.id);
    }
    const sameTitleIds = new Set(data.cards.filter(item => item.title === card.title).map(item => item.id));
    const position = [...matches].filter(id => sameTitleIds.has(id)).indexOf(card.id);
    assert(position >= 0, `Focus card is missing from search: ${card.id}`);
    await result.nth(position).click();
}

async function main() {
    const { values: options } = parseArgs({ options: {
        reader: { type: 'string' }, data: { type: 'string' }, output: { type: 'string' },
        focus: { type: 'string' }, playwright: { type: 'string' }, edge: { type: 'string' },
        help: { type: 'boolean' },
    } });
    if (options.help) return console.log(usage);
    assert(options.reader && options.data && options.output, usage);
    const dataPath = path.resolve(options.data);
    const data = JSON.parse(fs.readFileSync(dataPath, 'utf8'));
    assert(data.format === 'diana.reading-map' && data.cards?.length, 'Expected a nonempty Diana reading map.');
    const focus = selectFocus(data, options.focus);
    const { chromium } = playwrightModule(options);
    const output = path.resolve(options.output);
    fs.mkdirSync(path.dirname(output), { recursive: true });
    fs.mkdirSync(output);

    const report = { paper: data.paper.id, focus: focus.card.id, source_refs: focus.card.source_refs,
        formula_candidate: focus.expression, formula_visible: false, details_open: false,
        scopes: [], errors: [] };
    let browser;
    try {
        const edge = options.edge || process.env.DIANA_EDGE_PATH;
        browser = await chromium.launch({ headless: true,
            ...(edge ? { executablePath: path.resolve(edge) } : { channel: 'msedge' }) });
        report.edge_version = browser.version();
        const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
        page.on('pageerror', error => report.errors.push(error.message));

        async function settle(mode, target = null) {
            await page.waitForFunction(({ mode, target }) => {
                const state = window.__dianaSnapshot?.();
                const view = state?.view;
                const active = mode === 'focus' ? view?.focusId : view?.section;
                return view?.mode === mode && (!target || active === target) &&
                    state.nodes.length && state.nodes.every(node => node.measured?.height) &&
                    (mode !== 'focus' || state.nodes.some(node => node.id === target)) &&
                    !state.busy && !state.routingPending;
            }, { mode, target }, { timeout: 45000 });
            assert.equal(await page.getByRole('alert').count(), 0, 'The reader reported an error.');
        }

        async function capture(name) {
            const state = await page.evaluate(() => window.__dianaSnapshot());
            const screenshot = name + '.png';
            await page.screenshot({ path: path.join(output, screenshot), animations: 'disabled' });
            report.scopes.push({ name, screenshot, card_ids: state.scope.ids,
                blocked_routes: state.routes.filter(route => route.blocked).map(route => route.id) });
        }

        await page.goto(pathToFileURL(path.resolve(options.reader)).href);
        await page.locator('input[type=file]').setInputFiles(dataPath);
        await page.getByRole('heading', { name: data.paper.title, exact: true }).waitFor();
        await settle('overview');
        await capture('overview');
        for (const part of parts.filter(key => data.roots[key]?.length)) {
            const name = part[0].toUpperCase() + part.slice(1);
            await page.getByRole('button', { name, exact: true }).click();
            await settle('section', part);
            await capture(part);
        }

        await openFocus(page, data, focus.card);
        await settle('focus', focus.card.id);
        const focused = page.locator('.focused-card');
        await focused.waitFor();
        const details = focused.locator('.details-toggle');
        if (focus.card.details?.length) {
            await details.click();
            assert.equal(await details.getAttribute('aria-expanded'), 'true');
            report.details_open = true;
        }
        for (const id of focus.groups) {
            const group = focused.locator(`details[data-group-id=${JSON.stringify(id)}]`);
            if (await group.count() && await group.getAttribute('open') === null) {
                await group.locator(':scope > summary').click();
            }
        }
        await settle('focus', focus.card.id);
        if (focus.equationRef) {
            const ref = focus.equationRef;
            await focused.locator(`[data-equation-ref=${JSON.stringify(ref.story_id + '/' + ref.step_id)}]`).first().click();
            const step = page.locator(`[data-equation-story=${JSON.stringify(ref.story_id)}] [data-equation-step=${JSON.stringify(ref.step_id)}]`);
            assert.equal(await step.locator('.source-equation').textContent(), focus.expression);
            await step.locator('.source-equation').scrollIntoViewIfNeeded();
            report.formula_visible = true;
            report.equation_ref = ref;
        } else if (focus.expression) {
            const formula = focused.getByText(focus.expression, { exact: false }).first();
            if (await formula.isVisible()) {
                await formula.scrollIntoViewIfNeeded();
                report.formula_visible = true;
            }
        }
        await capture('focus');
        assert.deepEqual(report.errors, [], 'Browser runtime errors occurred.');
    } catch (error) {
        report.failure = error.message;
        throw error;
    } finally {
        writeJSON(output, 'report', report);
        if (browser) await browser.close();
    }
    console.log(`${report.scopes.length} views captured in ${output}`);
}

module.exports = {inspectDetails, selectFocus};
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1; });

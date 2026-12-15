import mist from './themes/morning-mist.json' with {type:'json'};
import midnight from './themes/midnight.json' with {type:'json'};
import contrast from './themes/high-contrast.json' with {type:'json'};

export const presets = [mist, midnight, contrast];
export const themeKey = 'diana:appearance:v1';
export const fonts = {
  serif: 'Georgia, "Times New Roman", serif',
  sans: '"Segoe UI", Arial, sans-serif',
  book: '"Palatino Linotype", "Book Antiqua", Palatino, serif'
};
export const ranges = {textSize:[17,26], spacing:[85,125], radius:[0,24], shadow:[0,40]};

// A theme contains data only. Never apply arbitrary CSS names, declarations or URLs.
export function validateTheme(value) {
  if(value?.format !== 'diana.theme' || value.version !== 1)
    throw new Error('Choose a Diana theme file (version 1).');
  if(typeof value.name !== 'string' || !value.name.trim() || value.name.length > 60)
    throw new Error('Use a theme name of 1 to 60 characters.');
  if(!['light','dark'].includes(value.mode) || typeof value.typeface!=='string' || !Object.hasOwn(fonts,value.typeface))
    throw new Error('Unknown appearance mode or typeface.');
  const theme = {format:value.format, version:1, name:value.name.trim(), mode:value.mode, typeface:value.typeface};
  for(const [key,[min,max]] of Object.entries(ranges)) {
    const n = value[key];
    if(!Number.isInteger(n) || n < min || n > max)
      throw new Error(key+' must be an integer from '+min+' to '+max+'.');
    theme[key] = n;
  }
  theme.colors = {};
  for(const key of Object.keys(mist.colors)) {
    const color = value.colors?.[key];
    if(typeof color !== 'string' || !/^#[0-9a-f]{6}$/i.test(color))
      throw new Error('Set '+key+' to a six-digit hex color like #146685.');
    theme.colors[key] = color;
  }
  return theme;
}

let sessionTheme;
export function readTheme() {
  if (sessionTheme) return sessionTheme;
  try { return validateTheme(JSON.parse(localStorage.getItem(themeKey))); }
  catch { return mist; }
}

export function saveTheme(theme) {
  sessionTheme = validateTheme(theme);
  try { localStorage.setItem(themeKey, JSON.stringify(sessionTheme)); return true; }
  catch { return false; }
}

export const metrics = t => [t.typeface, t.textSize, t.spacing].join('/');
export function applyTheme(theme, root = document.documentElement) {
  root.dataset.appearance = theme.mode;
  const {textSize, spacing, radius, shadow, typeface} = theme;
  const styles = {...theme.colors,
    'display-font':fonts[typeface], 'statement-size':textSize+'px',
    'detail-size':(textSize * .65).toFixed(1)+'px',
    'spacing':spacing/100, 'card-pad':(spacing*.16)+'px',
    'card-radius':radius+'px', 'card-depth':shadow/100
  };
  for(const [property,value] of Object.entries(styles)) root.style.setProperty('--'+property,String(value));
}

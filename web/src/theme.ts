import { type BrandVariants, createDarkTheme, createLightTheme, teamsHighContrastTheme, type Theme } from '@fluentui/react-components';

/** Violet is the colour of the infinity logo. The others have the same contrast at each step, so text on them stays as readable. */
export const ACCENTS: Record<string, BrandVariants> = {
  violet: {
    10: '#05020c', 20: '#170f2c', 30: '#25174c', 40: '#311e66', 50: '#3d2580', 60: '#4a2d99', 70: '#5736b1', 80: '#6440c4',
    90: '#7352ce', 100: '#8265d7', 110: '#9279df', 120: '#a28de6', 130: '#b2a1ec', 140: '#c3b6f2', 150: '#d4cbf7', 160: '#e6e0fb',
  },
  blue: {
    10: '#00030c', 20: '#03142c', 30: '#002049', 40: '#002b5d', 50: '#003771', 60: '#004285', 70: '#004e9b', 80: '#0059b0',
    90: '#0268ca', 100: '#2b79d5', 110: '#498bdd', 120: '#649de5', 130: '#7fafeb', 140: '#9bc1f2', 150: '#b7d3f7', 160: '#d4e5fb',
  },
  teal: {
    10: '#000505', 20: '#001819', 30: '#002628', 40: '#003235', 50: '#003e41', 60: '#024b4f', 70: '#03585c', 80: '#00656a',
    90: '#05757a', 100: '#01868c', 110: '#09989f', 120: '#00abb2', 130: '#49bbc1', 140: '#79cbd0', 150: '#a2dbde', 160: '#c8eaeb',
  },
  green: {
    10: '#000501', 20: '#001905', 30: '#00280c', 40: '#003413', 50: '#004119', 60: '#004f20', 70: '#005c27', 80: '#03692e',
    90: '#047a36', 100: '#008b3f', 110: '#359c54', 120: '#59ab6d', 130: '#78ba86', 140: '#96caa0', 150: '#b5dabb', 160: '#d3e9d6',
  },
  rose: {
    10: '#0b0103', 20: '#290912', 30: '#440a1e', 40: '#5a0928', 50: '#710732', 60: '#87083d', 70: '#9c0c48', 80: '#af1853',
    90: '#bc3562', 100: '#c94d72', 110: '#d46683', 120: '#de7d95', 130: '#e794a7', 140: '#efacba', 150: '#f6c4ce', 160: '#fbdce2',
  },
};
/** Small text one step larger than Fluent has it, softer corners, and lines that part areas without standing out. For every page alike. */
const SHAPE: Partial<Theme> = { fontSizeBase200: '13px', lineHeightBase200: '18px', borderRadiusMedium: '6px', borderRadiusLarge: '8px', borderRadiusXLarge: '12px' };
const LINES = { day: { colorNeutralStroke1: '#d6d6d6', colorNeutralStroke2: '#e8e8e8' }, night: { colorNeutralStroke1: '#575757', colorNeutralStroke2: '#3d3d3d' } };
/** Fluent darkens the brand colour of a name under the pointer, which is too weak on a dark row. */
const pointed = (brand: BrandVariants): Partial<Theme> => ({
  colorNeutralForeground2BrandHover: brand[130], colorNeutralForeground2BrandPressed: brand[140], colorNeutralForeground2BrandSelected: brand[130],
  colorNeutralForeground3BrandHover: brand[130], colorNeutralForeground3BrandPressed: brand[140], colorNeutralForeground3BrandSelected: brand[130],
  colorBrandForegroundLink: brand[120], colorBrandForegroundLinkHover: brand[130], colorBrandForegroundLinkPressed: brand[140],
});
const made = new Map<string, Theme>();
function themeOf(accent: string, night: boolean): Theme {
  const key = `${accent} ${night}`;
  const found = made.get(key);
  if (found) return found;
  const brand = ACCENTS[accent] ?? (ACCENTS.violet as BrandVariants);
  const theme = night ? { ...createDarkTheme(brand), ...SHAPE, ...LINES.night, ...pointed(brand), colorBrandForeground1: brand[120], colorBrandForeground2: brand[130] } : { ...createLightTheme(brand), ...SHAPE, ...LINES.day };
  made.set(key, theme);
  return theme;
}

export function themeFor(name: string, systemDark: boolean, accent = 'violet'): { theme: Theme; dark: boolean } {
  if (name === 'contrast') return { theme: teamsHighContrastTheme, dark: true };
  const wanted = name === 'dark' || (name === 'system' && systemDark);
  return { theme: themeOf(accent, wanted), dark: wanted };
}

/** Lines of a chart in fixed order, checked for colour blindness. A ninth line gets no colour of its own. */
export const SERIES = {
  light: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'],
  dark: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'],
};

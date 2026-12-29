import hooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

// Text from people, models and extensions must never become markup or code.
const MARKUP = [
  { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: 'Show text as text.' },
  { selector: "MemberExpression[property.name='innerHTML']", message: 'Show text as text.' },
];
// docs/engineering/10-design-system.md: colours and type come from the tokens of the theme.
const COLOUR = '/#[0-9a-f]{3,8}([^0-9a-z]|$)|(rgb|hsl)a?[(]|(^| )(white|black|gr[ae]y|silver|red|green|blue|yellow|orange|purple|violet|pink|brown)( |$)/i';
const LOOK = 'Property[key.name=/colou?r|background|border|outline|shadow|^fill$|^stroke$/i]';
const TYPE = ":matches(Property[key.name=/^font(Size)?$/], Property[key.value=/^font(Size)?$/])";
const SIZE = '/^[^(]*(^| )[0-9.]+(px|rem|em|pt|%)/';
const LOOKS = [
  ...['Literal[value', 'TemplateElement[value.raw'].map((text) => ({ selector: `${LOOK} ${text}=${COLOUR}]`, message: 'Take a colour from tokens. New ones belong in theme.ts.' })),
  ...['Literal[value', 'TemplateElement[value.raw'].map((text) => ({ selector: `${TYPE} ${text}=${SIZE}]`, message: 'Take a size from tokens.fontSizeBase….' })),
  { selector: "Property[key.name='fontSize'] > Literal[value>0]", message: 'Take a size from tokens.fontSizeBase….' },
];

export default tseslint.config(
  ...tseslint.configs.strict,
  { plugins: { 'react-hooks': hooks }, rules: hooks.configs.recommended.rules },
  {
    rules: {
      'no-restricted-syntax': ['error', ...MARKUP, ...LOOKS],
      'no-eval': 'error',
      'no-new-func': 'error',
      'no-restricted-imports': ['error', { patterns: [
        { group: ['@mui/*', 'antd', '@chakra-ui/*', '@fluentui/react', '@radix-ui/*', '@headlessui/*', '@heroicons/*', '@emotion/*', 'styled-components', 'lucide-react'] },
        { regex: '^react-icons(/|$)' },
      ] }],
    },
  },
  { files: ['src/theme.ts', 'src/**/*.test.ts', 'e2e/**'], rules: { 'no-restricted-syntax': ['error', ...MARKUP] } },
);

// eslint-config-next ships a native ESLint flat-config array (Linter.Config[])
// as of v16, so it is imported and spread directly rather than bridged
// through @eslint/eslintrc's FlatCompat, which is only for translating
// legacy shareable configs and mishandles this package's plugin graph.
import nextCoreWebVitals from "eslint-config-next/core-web-vitals";

const eslintConfig = [
  ...nextCoreWebVitals,
  {
    ignores: [
      "node_modules/**",
      ".next/**",
      "out/**",
      "build/**",
      "next-env.d.ts",
      ".venv/**",
      ".pytest_cache/**",
      "data/**",
      "artifacts/**",
      "experiments/**",
      "reports/**",
      "src/**",
      "tests/**",
      "scripts/**",
      "notebooks/**",
    ],
  },
];

export default eslintConfig;

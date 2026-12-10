@anthropic-ai/sdk 1.19.0, bundled with esbuild (ESM, minified) for in-browser use.
Rebuild: npm i @anthropic-ai/sdk esbuild; echo 'export { default } from "@anthropic-ai/sdk";' > e.mjs; npx esbuild e.mjs --bundle --format=esm --minify --platform=browser --target=es2020 --outfile=sdk.mjs

// Production build (and --watch for development) with esbuild.
// Output: dist/index.html + dist/assets/app-[hash].js|css + fonts, served by Flask.
import { context, build } from "esbuild";
import { cp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import path from "node:path";

const watch = process.argv.includes("--watch");
const outdir = "dist";

/** @type {import('esbuild').BuildOptions} */
const options = {
  entryPoints: { app: "src/main.tsx" },
  bundle: true,
  outdir: path.join(outdir, "assets"),
  format: "esm",
  splitting: true,
  target: ["es2022", "chrome115", "firefox115", "safari16"],
  jsx: "automatic",
  minify: !watch,
  sourcemap: true,
  legalComments: "linked",
  entryNames: watch ? "[name]" : "[name]-[hash]",
  assetNames: "[name]-[hash]",
  loader: { ".woff": "file", ".woff2": "file", ".svg": "file" },
  define: { "process.env.NODE_ENV": JSON.stringify(watch ? "development" : "production") },
  metafile: true,
  logLevel: "info",
  // Lets a sandbox without node_modules point at a shared package directory.
  nodePaths: process.env.SL_NODE_PATHS ? process.env.SL_NODE_PATHS.split(path.delimiter) : [],
};

async function writeIndex(metafile) {
  const outputs = Object.keys(metafile.outputs).map((file) => path.relative(outdir, file).split(path.sep).join("/"));
  const js = outputs.find((file) => /^assets\/app(-[A-Z0-9]+)?\.js$/i.test(file));
  const css = outputs.find((file) => /^assets\/app(-[A-Z0-9]+)?\.css$/i.test(file));
  if (!js || !css) throw new Error("Build outputs not found");
  // Preload the two faces used above the fold so text does not reflow when the font arrives.
  const fonts = outputs.filter((file) => /FiraSans-(Regular|SemiBold)-[A-Z0-9]+\.woff$/i.test(file));
  const preload = fonts.map((file) => `<link rel="preload" href="/${file}" as="font" type="font/woff" crossorigin />`).join("\n    ");
  const template = await readFile("index.html", "utf8");
  const html = template
    .replace("%APP_CSS%", `/${css}`)
    .replace("%APP_JS%", `/${js}`)
    .replace("<!-- %FONT_PRELOAD% -->", preload);
  await writeFile(path.join(outdir, "index.html"), html);
}

await rm(outdir, { recursive: true, force: true });
await mkdir(path.join(outdir, "assets"), { recursive: true });
await cp("public", outdir, { recursive: true });

if (watch) {
  const ctx = await context({
    ...options,
    plugins: [{ name: "index", setup: (b) => b.onEnd((result) => result.metafile && writeIndex(result.metafile)) }],
  });
  await ctx.watch();
  console.log("Watching src/ — rebuilds dist/ on change.");
} else {
  const result = await build(options);
  await writeIndex(result.metafile);
  const bytes = Object.entries(result.metafile.outputs)
    .filter(([file]) => /\.(js|css)$/.test(file))
    .map(([file, info]) => `${path.basename(file)} ${(info.bytes / 1024).toFixed(1)} kB`);
  console.log(`Built: ${bytes.join(", ")}`);
}

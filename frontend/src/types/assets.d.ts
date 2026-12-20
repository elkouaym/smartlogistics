// Side-effect and asset imports handled by esbuild (see build.mjs loaders).
declare module "*.css";
declare module "*.woff" {
  const url: string;
  export default url;
}
declare module "*.svg" {
  const url: string;
  export default url;
}

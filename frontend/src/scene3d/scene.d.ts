import type * as THREE from "three";

export interface SceneFrame { u: number; tt: number; loop: number }
export interface SceneApi {
  renderer: THREE.WebGLRenderer;
  render: (time: number, view?: string) => SceneFrame;
  setSize: (width: number, height: number) => void;
}
export function createScene(
  canvas: HTMLCanvasElement,
  options: { vanUrl: string; parcelsUrl: string; quality?: "high" | "low"; mode?: "map" | "studio" },
): Promise<SceneApi>;

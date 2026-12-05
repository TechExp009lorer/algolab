/** Concrete colors for canvas charts (lightweight-charts / Recharts), per theme. */
export type ChartPalette = {
  text: string;
  muted: string;
  grid: string;
  border: string;
  crosshair: string;
  up: string;
  down: string;
  upVolume: string;
  downVolume: string;
  primary: string;
  benchmark: string;
  warning: string;
  tooltipBg: string;
  tooltipBorder: string;
  series: string[];
};

export const DARK: ChartPalette = {
  text: "#c9d1e3",
  muted: "#8892a8",
  grid: "rgba(148, 163, 196, 0.08)",
  border: "rgba(148, 163, 196, 0.18)",
  crosshair: "rgba(201, 209, 227, 0.45)",
  up: "#2ebd85",
  down: "#f6465d",
  upVolume: "rgba(46, 189, 133, 0.35)",
  downVolume: "rgba(246, 70, 93, 0.35)",
  primary: "#8b7cf6",
  benchmark: "#5fb3ea",
  warning: "#e8b44c",
  tooltipBg: "#1a2033",
  tooltipBorder: "rgba(148, 163, 196, 0.25)",
  series: ["#8b7cf6", "#5fb3ea", "#e8b44c", "#2ebd85", "#e86aa6", "#a3aec2"],
};

export const LIGHT: ChartPalette = {
  text: "#2a3247",
  muted: "#6b7489",
  grid: "rgba(42, 50, 71, 0.07)",
  border: "rgba(42, 50, 71, 0.18)",
  crosshair: "rgba(42, 50, 71, 0.4)",
  up: "#119c6a",
  down: "#d9344d",
  upVolume: "rgba(17, 156, 106, 0.3)",
  downVolume: "rgba(217, 52, 77, 0.3)",
  primary: "#5b47e0",
  benchmark: "#2b86c5",
  warning: "#b7861c",
  tooltipBg: "#ffffff",
  tooltipBorder: "rgba(42, 50, 71, 0.15)",
  series: ["#5b47e0", "#2b86c5", "#b7861c", "#119c6a", "#c53f86", "#6b7489"],
};

export function paletteFor(theme: string | undefined): ChartPalette {
  return theme === "light" ? LIGHT : DARK;
}

import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: "#FAF7F2",
        sand: "#F2ECE1",
        terracotta: { DEFAULT: "#C85A32", dark: "#A33F1E", light: "#F7DFD3" },
        saffron: { DEFAULT: "#D97706", light: "#FEF3C7" },
        charcoal: { DEFAULT: "#1F1916", soft: "#655850" },
        sage: "#4E7450",
      },
      fontFamily: {
        serif: ['"Iowan Old Style"', '"Palatino Linotype"', "Palatino", "Georgia", "serif"],
        sans: ['"Segoe UI Variable"', '"Segoe UI"', "ui-sans-serif", "system-ui", "-apple-system", "Roboto", "sans-serif"],
        mono: ['"Cascadia Code"', '"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // ForgeAI design tokens
        bg: "#F7F9F7",
        surface: "#FFFFFF",
        primary: "#22C55E",
        "primary-hover": "#16A34A",
        ink: "#202820",
        muted: "#778178",
        line: "#E7ECE7",
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
      },
      borderRadius: {
        xl: "0.75rem",
      },
      boxShadow: {
        card: "0 1px 2px 0 rgba(16, 24, 16, 0.04), 0 1px 3px 0 rgba(16, 24, 16, 0.06)",
      },
    },
  },
  plugins: [],
};

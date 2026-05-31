/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          "SF Pro Text",
          "SF Pro Display",
          "Segoe UI",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
      },
      fontSize: {
        body: ["17px", { lineHeight: "1.47" }],
      },
      borderRadius: {
        ios: "22px",
        pill: "9999px",
        sheet: "28px",
      },
      boxShadow: {
        ios: "0 24px 80px -12px rgba(0, 0, 0, 0.12)",
        "ios-dark": "0 24px 80px -12px rgba(0, 0, 0, 0.45)",
        sheet: "0 -8px 40px -8px rgba(0, 0, 0, 0.15)",
      },
      colors: {
        accent: "var(--accent)",
        surface: "var(--surface)",
        "surface-elevated": "var(--surface-elevated)",
        label: "var(--label)",
        "label-secondary": "var(--label-secondary)",
        separator: "var(--separator)",
        canvas: "var(--canvas)",
      },
      maxWidth: {
        chat: "720px",
      },
    },
  },
  plugins: [],
};

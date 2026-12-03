export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#182230",
        muted: "#718096",
        line: "#E7EBF2",
        canvas: "#F7F9FC",
        primary: "#5C4DFF",
        soft: "#EEF1FF",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 5px 22px rgba(24,34,48,.045)",
      },
    },
  },
  plugins: [],
};

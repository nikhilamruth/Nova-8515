/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        gpay: {
          blue: "#1A73E8",
          blueDark: "#1557B0",
          blueSoft: "#E8F0FE",
          green: "#0F9D58",
          greenSoft: "#E6F4EA",
          amber: "#F29900",
          amberSoft: "#FEF7E0",
          red: "#D93025",
          redSoft: "#FCE8E6",
          surface: "#FFFFFF",
          canvas: "#F6F8FC",
          border: "#E5E7EB",
        },
      },
      fontFamily: {
        sans: ["Plus Jakarta Sans", "Inter", "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        soft: "0 1px 2px rgba(60,64,67,0.08), 0 1px 3px 1px rgba(60,64,67,0.05)",
        lift: "0 4px 16px rgba(60,64,67,0.10), 0 1px 4px rgba(60,64,67,0.06)",
      },
    },
  },
  plugins: [],
};

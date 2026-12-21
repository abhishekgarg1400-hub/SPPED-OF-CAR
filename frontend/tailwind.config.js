/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
      colors: {
        obsidian: '#070B14',
        carbon: '#0D1321',
        panel: '#111827',
        borderdim: '#1E293B',
        cyanaccent: '#00D4FF',
      },
    },
  },
  plugins: [],
};

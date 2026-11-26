/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          850: '#172033',
          900: '#0f172a',
          950: '#090e1a',
        },
      },
    },
  },
  plugins: [],
}

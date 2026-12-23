/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // Brand theme: forest green (primary), maroon (accent), cream and ivory (surfaces).
        forest: {
          DEFAULT: '#14532D',
          dark: '#0B3D20',
          light: '#2E7D32',
          mist: '#E9F0DA',
        },
        maroon: {
          DEFAULT: '#8B1E2D',
          dark: '#6A1522',
          light: '#A8485A',
        },
        cream: {
          DEFAULT: '#F8F3E6',
          dark: '#ECE3CC',
        },
        ivory: '#FFFDF7',
        leaf: '#F1EDCF',
      },
      fontFamily: {
        sans: ['Poppins', 'system-ui', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
}

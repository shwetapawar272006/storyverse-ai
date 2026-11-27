/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['Fraunces', 'Georgia', 'serif'],
        serif: ['"Source Serif 4"', 'Georgia', 'serif'],
      },
      colors: {
        ink: {
          950: '#0d0b14',
          900: '#141020',
          850: '#1a1528',
          800: '#221b33',
          700: '#322747',
        },
        gold: {
          300: '#f3d9a4',
          400: '#e7c27d',
          500: '#d9a441',
          600: '#b9862f',
        },
        parchment: '#f5efe3',
      },
      boxShadow: {
        glow: '0 0 40px rgba(217,164,65,0.12)',
        card: '0 10px 30px rgba(0,0,0,0.35)',
      },
      keyframes: {
        fadeIn: { from: { opacity: 0, transform: 'translateY(8px)' }, to: { opacity: 1, transform: 'none' } },
        shimmer: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
      },
      animation: {
        fadeIn: 'fadeIn 0.5s ease both',
        shimmer: 'shimmer 1.6s linear infinite',
      },
    },
  },
  plugins: [],
};

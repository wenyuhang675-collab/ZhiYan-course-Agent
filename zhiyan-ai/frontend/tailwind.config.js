/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0F172A',
        muted: '#64748B',
        canvas: '#F8FAFC',
        brand: '#4F46E5',
        'brand-soft': '#EEF2FF',
      },
      fontFamily: {
        sans: ['Inter', '"PingFang SC"', '"Microsoft YaHei"', 'system-ui', 'sans-serif'],
      },
      maxWidth: {
        chat: '760px',
      },
    },
  },
  plugins: [],
}

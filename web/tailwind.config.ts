import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'media', // follows the operating system setting
  theme: { extend: {} },
  plugins: [],
} satisfies Config

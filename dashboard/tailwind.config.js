/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        paper: {
          bg: '#FAF9F5',
          surface: '#FFFFFF',
          subtle: '#F4F3EE',
          muted: '#EAE8DF',
          border: '#E3E0D6',
          borderDark: '#D1CEC4',
        },
        ink: {
          primary: '#1F1E1D',
          secondary: '#54524F',
          muted: '#8C8983',
          faint: '#B8B5AD',
        },
        claude: {
          terracotta: '#C25E3E',
          terracottaHover: '#AC4E30',
          terracottaLight: '#FDF3EE',
          amber: '#D97706',
          amberLight: '#FEF3C7',
          sage: '#4E876A',
          sageLight: '#EEF7F2',
          teal: '#3B7A8C',
          tealLight: '#EFF8FA',
          plum: '#7E5A8A',
          plumLight: '#F7EFF9',
        },
      },
      fontFamily: {
        sans: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      boxShadow: {
        'paper-sm': '0 1px 2px rgba(0, 0, 0, 0.04)',
        'paper-md': '0 4px 12px rgba(0, 0, 0, 0.05), 0 1px 3px rgba(0, 0, 0, 0.03)',
        'paper-lg': '0 12px 28px rgba(0, 0, 0, 0.08), 0 2px 6px rgba(0, 0, 0, 0.04)',
      },
    },
  },
  plugins: [],
};

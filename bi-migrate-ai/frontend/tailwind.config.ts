import type { Config } from 'tailwindcss'
import path from 'path'

const config: Config = {
  content: [
    path.join(__dirname, './index.html'),
    path.join(__dirname, './src/**/*.{ts,tsx}'),
  ],
  theme: {
    extend: {
      colors: {
        'bg-primary': '#0A0E1A',
        'bg-secondary': '#111827',
        'bg-card': '#1A2235',
        'bg-elevated': '#1E2A3D',
        'border-default': '#2A3A52',
        'border-subtle': '#1E2D44',
        'border-strong': '#3D5170',
        'text-primary': '#F1F5F9',
        'text-secondary': '#94A3B8',
        'text-muted': '#475569',
        'accent-primary': '#3B82F6',
        'accent-hover': '#2563EB',
        'accent-glow': 'rgba(59,130,246,0.3)',
        success: '#10B981',
        warning: '#F59E0B',
        error: '#EF4444',
        manual: '#8B5CF6',
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      borderRadius: {
        card: '8px',
        input: '6px',
        badge: '4px',
      },
      boxShadow: {
        card: '0 4px 24px rgba(0,0,0,0.4)',
        elevated: '0 8px 40px rgba(0,0,0,0.6)',
      },
      animation: {
        shimmer: 'shimmer 1.5s infinite',
        'pulse-glow': 'pulse-glow 2s ease-in-out infinite',
        'slide-up': 'slide-up 0.3s ease-out',
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(59,130,246,0.3)' },
          '50%': { boxShadow: '0 0 20px 4px rgba(59,130,246,0.3)' },
        },
        'slide-up': {
          '0%': { opacity: '0', transform: 'translateY(12px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
}

export default config

/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./templates/**/*.html",
    "./static/**/*.js",
  ],
  theme: {
    extend: {
      animation: {
        'fade-in': 'fadeIn 0.3s ease-in-out',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      backgroundImage: {
        'select-arrow': "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%236B7280'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M19 9l-7 7-7-7'%3E%3C/path%3E%3C/svg%3E\")",
        'search-icon': "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' fill='none' viewBox='0 0 24 24' stroke='%236B7280'%3E%3Cpath stroke-linecap='round' stroke-linejoin='round' stroke-width='2' d='M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z'%3E%3C/path%3E%3C/svg%3E\")",
      },
    },
  },
  plugins: [
    function({ addComponents, theme }) {
      addComponents({
        '.form-select': {
          backgroundImage: theme('backgroundImage.select-arrow'),
          backgroundRepeat: 'no-repeat',
          backgroundPosition: 'right 12px center',
          backgroundSize: '16px',
        },
        '.modal-search-input': {
          backgroundImage: theme('backgroundImage.search-icon'),
          backgroundRepeat: 'no-repeat',
          backgroundPosition: '12px center',
          backgroundSize: '16px',
        },
        '.form-checkbox:checked::after': {
          content: '"✓"',
          position: 'absolute',
          color: 'white',
          fontSize: '12px',
          left: '2px',
          top: '-2px',
        },
        '.form-radio:checked::after': {
          content: '""',
          position: 'absolute',
          width: '8px',
          height: '8px',
          background: 'white',
          borderRadius: '50%',
          left: '2px',
          top: '2px',
        },
      })
    },
  ],
} 
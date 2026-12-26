/** The Athena owl, in the color of the text around it. public/icon.svg has the same shape. */
export default function Mark({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="9 9.3 30 30" className={className} aria-hidden="true">
      {/* The mask cuts out the eyes and the beak, so the owl works on every background. */}
      <mask id="owl">
        <path
          d="M12.8 11.5c3.3 2.2 7 3.1 11.2 3.1s7.9-.9 11.2-3.1c1.5 3.8 2.2 7.9 2.2 12.3 0 8.2-5.4 13.4-13.4 13.4S10.6 32 10.6 23.8c0-4.4.7-8.5 2.2-12.3Z"
          fill="#fff"
          stroke="#fff"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <path d="M22.1 26.5h3.8L24 30.8Z" fill="#000" />
        <g fill="#fff" stroke="#000" strokeWidth="2.7">
          <circle cx="17.6" cy="22.6" r="3.65" />
          <circle cx="30.4" cy="22.6" r="3.65" />
        </g>
      </mask>
      <rect x="9" y="9.3" width="30" height="30" fill="currentColor" mask="url(#owl)" />
    </svg>
  )
}

/** The crescent from the logo. It marks each answer, and turns while Athena works on one. */
export default function Crescent({ working }: { working: boolean }) {
  return (
    <svg
      viewBox="0 0 18 18"
      className={`size-[18px] fill-none stroke-primary stroke-[1.75] ${working ? 'animate-orbit motion-reduce:animate-none' : ''}`}
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M12.5 2.94A7 7 0 0 0 4.5 14.36" />
    </svg>
  )
}

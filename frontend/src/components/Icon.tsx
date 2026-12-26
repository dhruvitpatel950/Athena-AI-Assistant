const paths = {
  plus: 'M9 3.75v10.5M3.75 9h10.5',
  compose: 'M8.25 3.75H5.25a1.5 1.5 0 0 0-1.5 1.5v7.5a1.5 1.5 0 0 0 1.5 1.5h7.5a1.5 1.5 0 0 0 1.5-1.5v-3M13.2 2.9a1.3 1.3 0 0 1 1.9 1.9L9.4 10.5l-2.5.6.6-2.5z',
  chevron: 'M7 5.25 10.75 9 7 12.75',
  file: 'M10.5 2.25H5.25a1.5 1.5 0 0 0-1.5 1.5v10.5a1.5 1.5 0 0 0 1.5 1.5h7.5a1.5 1.5 0 0 0 1.5-1.5V6zM10.5 2.25V6h3.75',
  chat: 'M3 4.5h12v8.25H8.25L5.25 15v-2.25H3z',
  costs: 'M3.75 14.25V9.75M9 14.25V3.75M14.25 14.25V7.5',
  library: 'M3.75 3h3v12h-3zM6.75 3h3v12h-3zM10.5 4.1l2.6-.7 2.6 10.9-2.6.7z',
  send: 'M9 14.25V3.75M4.5 8.25 9 3.75l4.5 4.5',
  list: 'M3 4.5h12M3 9h12M3 13.5h7.5',
  delete: 'M3.75 5.25h10.5M7.5 5.25V3h3v2.25M5.25 5.25l.75 9.75h6l.75-9.75',
  logout: 'M7.5 15H4.5A1.5 1.5 0 0 1 3 13.5v-9A1.5 1.5 0 0 1 4.5 3h3M11.25 12.75 15 9l-3.75-3.75M15 9H7.5',
  stop: 'M5.25 5.25h7.5v7.5h-7.5z',
}

export default function Icon({ name }: { name: keyof typeof paths }) {
  return (
    <svg
      viewBox="0 0 18 18"
      className="size-[18px] shrink-0 fill-none stroke-current stroke-[1.35]"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  )
}

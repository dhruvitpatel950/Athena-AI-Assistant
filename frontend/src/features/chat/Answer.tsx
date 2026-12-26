import { memo } from 'react'
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Source } from '../../lib/chat'

const CITATION = '#source'
const plugins = [remarkGfm]

// Answers are untrusted. react-markdown does not render raw HTML, and these rules cover the rest.
const components: Components = {
  // A remote image can send private text to another website, so show only its address.
  img: ({ src, alt }) => (
    <span>
      [Image not loaded: {alt} {String(src ?? '')}]
    </span>
  ),
  // Show the full address, so a link cannot hide where it goes.
  a: ({ href, children }) =>
    href === CITATION ? (
      <span className="citation">
        <span className="sr-only">Source </span>
        {children}
      </span>
    ) : (
      <a href={href} target="_blank" rel="noopener noreferrer">
        {children}
        {href && children !== href && ` (${href})`}
      </a>
    ),
}

export default memo(function Answer({ content, sources = [] }: { content: string; sources?: Source[] }) {
  // Only [S1] to the last source. A book can contain the same characters.
  const text = content.replace(/\[S(\d+)\]/g, (all, n) => (sources[n - 1] ? `[${n}](${CITATION})` : all))
  return (
    <>
      <div className="answer">
        <Markdown remarkPlugins={plugins} components={components}>
          {text}
        </Markdown>
      </div>
      {sources.length > 0 && (
        <>
          <h3 className="mt-5 text-[13px] leading-5 font-medium text-soft">Sources</h3>
          <ol className="sources">
            {sources.map(({ document, section, page_start, page_end }, index) => (
              <li key={index}>
                {document}, {page_start === page_end ? `page ${page_start}` : `pages ${page_start}–${page_end}`}
                {section && <span className="text-muted"> · {section}</span>}
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  )
})

import { memo } from 'react'
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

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
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
      {href && children !== href && ` (${href})`}
    </a>
  ),
}

export default memo(function Answer({ content }: { content: string }) {
  return (
    <div className="answer">
      <Markdown remarkPlugins={plugins} components={components}>
        {content}
      </Markdown>
    </div>
  )
})

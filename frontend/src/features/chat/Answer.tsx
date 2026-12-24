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
    <a href={href} target="_blank" rel="noopener noreferrer" className="break-all">
      {children}
      {href && children !== href && ` (${href})`}
    </a>
  ),
}

export default memo(function Answer({ content }: { content: string }) {
  return (
    <div className="prose prose-invert max-w-none wrap-break-word prose-a:text-primary prose-pre:bg-surface prose-code:text-slate-100">
      <Markdown remarkPlugins={plugins} components={components}>
        {content}
      </Markdown>
    </div>
  )
})

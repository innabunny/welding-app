import { useTheme } from '@/shared/lib/theme'

const darkPalette: Record<string, string> = {
  white: '#15232d', '#253746': '#dce7ed', '#344554': '#b3c9d6',
  '#667681': '#647d8e', '#526573': '#a5b9c7', '#d5dce1': '#405662',
  '#c2dbe3': '#396579',
}

export function JointSketchImage({ svg, alt, className }: { svg: string; alt: string; className?: string }) {
  const dark = useTheme((state) => state.theme === 'dark')
  const source = dark ? svg.replace(/(fill|stroke)="(white|#[0-9a-f]{6})"/gi, (match, attr: string, color: string) => {
    const replacement = darkPalette[color.toLowerCase()]
    return replacement ? `${attr}="${replacement}"` : match
  }) : svg
  return <img className={className} alt={alt} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(source)}`} />
}

/** Намерение подобрать режим; не путать с обычным поиском по марке/детали. */
export interface ModeQuery {
  process: string | null
  material: string | null
  thickness: string | null
}

export function parseModeQuery(query: string): ModeQuery | null {
  const text = query.trim()
  const hasIntent = /режим|параметр|подбер|подбор|подобрать|рекоменд/ui.test(text)
    || (/(?:^|\s)(?:TIG|WIG|GTAW|MIG|MAG|GMAW|РИН|РАД)(?=\s|$)/iu.test(text) && /\d+(?:[.,]\d+)?\s*(?:мм|mm)(?![a-zа-яё])/iu.test(text))
  if (!hasIntent) return null

  let process: string | null = null
  if (/(?:^|\s)(?:TIG|WIG|GTAW|РИН|РАД)(?=\s|$)|аргонодуг/iu.test(text)) process = 'tig'
  else if (/(?:^|\s)(?:MIG|MAG|GMAW)(?=\s|$)|полуавтомат/iu.test(text)) process = 'mig'
  else if (/плазмен/iu.test(text)) process = 'plasma'
  else if (/электронно.лучев/iu.test(text)) process = 'ebw'

  // Распознаём типовые буквенно-цифровые марки (12Х18Н10Т, 09Г2С).
  // Марка 20 и другие чисто цифровые обозначения пока требуют доработки.
  const material = text.match(/(?<![A-ZА-ЯЁ0-9])\d{1,3}[A-ZА-ЯЁ][A-ZА-ЯЁ0-9-]{1,}(?![A-ZА-ЯЁ0-9])/iu)?.[0] ?? null
  const thickness = text.match(/(\d+(?:[.,]\d+)?)\s*(?:мм|mm)(?![a-zа-яё])/iu)?.[1]?.replace(',', '.') ?? null
  return { process, material, thickness }
}

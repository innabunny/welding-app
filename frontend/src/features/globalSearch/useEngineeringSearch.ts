import { useQuery } from '@tanstack/react-query'
import { fetchEngineeringAnalysis, fetchEngineeringExploration } from '@/shared/api/weldingCards'
import { getEngineeringQueryIssue, parseModeQuery } from './modeQuery'

/** Единый запрос инженерных аналогов для модалки и рабочего места технолога. */
export function useEngineeringSearch(text: string, enabled = true) {
  const stableModeQuery = parseModeQuery(text)
  const queryIssue = stableModeQuery ? getEngineeringQueryIssue(text) : null
  const modeReady = Boolean(stableModeQuery?.material) && !queryIssue
  const exploration = useQuery({
    queryKey: ['global-search', 'engineering-explore', stableModeQuery],
    queryFn: () => fetchEngineeringExploration({
      goal: stableModeQuery?.goal ?? 'mode',
      material: stableModeQuery?.material ?? '',
      ...(stableModeQuery?.process ? { process: stableModeQuery.process } : {}),
      ...(stableModeQuery?.thickness ? { thickness: stableModeQuery.thickness } : {}),
      ...(stableModeQuery?.methodHint ? { methodHint: stableModeQuery.methodHint } : {}),
      ...(stableModeQuery?.weldingMode ? { weldingMode: stableModeQuery.weldingMode } : {}),
      ...(stableModeQuery?.grooveType ? { grooveType: stableModeQuery.grooveType } : {}),
      ...(stableModeQuery?.jointType ? { jointType: stableModeQuery.jointType } : {}),
      ...(stableModeQuery?.standard ? { standard: stableModeQuery.standard } : {}),
      ...(stableModeQuery?.legSize ? { legSize: stableModeQuery.legSize } : {}),
    }),
    enabled: modeReady && enabled,
    staleTime: 15_000,
    retry: 1,
  })

  // Сохраняем прежний поиск аналогов, только если точный общий запрос
  // не нашёл данных и при переходе к старому API не потеряются фильтры.
  const useNearbyFallback = Boolean(!queryIssue && exploration.data?.found === false && exploration.data.materialRecognized
    && stableModeQuery?.process && stableModeQuery.thickness && !stableModeQuery.goal
    && !stableModeQuery.grooveType && !stableModeQuery.jointType && !stableModeQuery.standard && !stableModeQuery.legSize)
  const mode = useQuery({
    queryKey: ['global-search', 'mode-preview', stableModeQuery],
    queryFn: () => fetchEngineeringAnalysis({
      process: stableModeQuery?.process ?? '',
      material: stableModeQuery?.material ?? '',
      thickness: stableModeQuery?.thickness ?? '',
      ...(stableModeQuery?.methodHint ? { methodHint: stableModeQuery.methodHint } : {}),
      ...(stableModeQuery?.weldingMode ? { weldingMode: stableModeQuery.weldingMode } : {}),
    }),
    enabled: useNearbyFallback && enabled,
    staleTime: 15_000,
    retry: 1,
  })

  return { exploration, mode, useNearbyFallback, modeReady, queryIssue, parsed: stableModeQuery }
}

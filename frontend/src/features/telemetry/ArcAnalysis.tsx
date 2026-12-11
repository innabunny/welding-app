import { useId, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { CartesianGrid, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '@/shared/api/client'
import { formatNumber, formatRange } from '@/shared/lib/format'
import { ErrorState, SkeletonRows } from '@/shared/ui/States'
import { formatDay, formatTime } from './format'

interface Stats { mean: number | null; min: number | null; max: number | null; std: number | null; rms: number | null }
interface Phase { kind: 'initial_hold' | 'rise' | 'main' | 'fall' | 'final_hold'; start: number; end: number; current: Stats; voltage: Stats }
interface Anomaly { kind: 'low_voltage'; start: number; end: number; minVoltage: number; meanCurrent: number }
interface Cycle { initialCurrent: number; initialPercent: number; mainCurrent: number; riseSeconds: number; mainSeconds: number; fallSeconds: number; finalCurrent: number; finalPercent: number; phases: Phase[] }
interface Point { t: number; i: number | null; u: number | null; fi: number | null; fu: number | null; power: number | null; sequence: number; arc: boolean; sourceOn: number | null }
interface Ignition { beforeVoltage: number; afterVoltage: number; minVoltage: number; maxVoltage: number; deltaVoltage: number }
interface Raw { ignition: Ignition | null; association: string; bootId: string; firstSequence: number; lastSequence: number; duration: number; count: number; validCount: number; frequency: number | null; maxGapMs: number | null; gaps: number; missingSequence: number; current: Stats; voltage: Stats; power: Stats; energyJ: number | null; coveredSeconds: number; cycle: Cycle | null; anomalies: Anomaly[]; points: Point[] }
interface Plan { cardNo: string; revision: number; passNo: number; currentMin: number | null; currentMax: number | null; voltageMin: number | null; voltageMax: number | null; pulseCurrent: number | null; pulseTime: number | null; pauseCurrent: number | null; pauseTime: number | null }
interface Detail { version: string; process: string; method: string; arcId: number; sessionId: number; equipmentId: number; equipment: string; welder: string; startedAt: string; finishedAt: string | null; node: string | null; part: string | null; operation: string | null; seam: string | null; card: {number:string;revision:number}|null; plan: Plan | null; sourceSetpoints: null; raw: Raw | null; reason: string | null; fallback: { points: {t:number; i:number; u:number}[]; total:number } | null }
const section = 'rounded-[8px] bg-panel px-4 py-4 ring-1 ring-line sm:px-5'
const button = 'rounded-[6px] px-3 py-1.5 text-sm text-fg2 ring-1 ring-line hover:bg-panel2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary'
const colors = {i:'rgb(var(--c-primary))', u:'rgb(var(--c-volt))', power:'rgb(var(--c-success))', crit:'rgb(var(--c-danger))', muted:'rgb(var(--c-muted))', grid:'rgb(var(--c-border) / 0.6)'}
const phaseNames = {initial_hold:'Удержание начального тока',final_hold:'Удержание конечного тока',rise:'Нарастание',main:'Основная фаза',fall:'Спад'}
const reasons: Record<string,string> = {open_arc:'Анализ доступен после завершения дуги.',unknown_node:'Исторический идентификатор узла отсутствует.',too_long:'Дуга превышает лимит первой версии анализа.',no_table:'Хранилище исходных измерений ещё не создано.',unmatched:'Не удалось однозначно сопоставить исходные измерения и дугу.',no_samples:'Исходные измерения не найдены.'}
const fmt = (v:number|null, digits=2) => formatNumber(v,digits)
const value = (v:number|null, unit:string, digits=2) => v===null ? '—' : `${fmt(v,digits)} ${unit}`
type Range = [number,number]
type DisplayPoint = { t:number; i:number|null; u:number|null; power:number|null; sequence:number }

// Retain extrema of every displayed channel per bucket, not every Nth point.
function chartRows(points: Point[], range: Range, filtered: boolean): DisplayPoint[] {
  const selected = points.filter(p => p.t>=range[0] && p.t<=range[1]).map(p=>({t:p.t,i:filtered?p.fi:p.i,u:filtered?p.fu:p.u,power:filtered?(p.fi!==null&&p.fu!==null?p.fi*p.fu:null):p.power,sequence:p.sequence}))
  const step = Math.max(1,Math.ceil(selected.length/900))
  const rows: DisplayPoint[] = []
  for(let offset=0;offset<selected.length;offset+=step){
    const chunk=selected.slice(offset,offset+step)
    const keep=new Set<DisplayPoint>()
    const first=chunk[0],last=chunk.at(-1)
    if(first) keep.add(first)
    if(last) keep.add(last)
    for(const key of ['i','u','power'] as const){
      let low:DisplayPoint|undefined, high:DisplayPoint|undefined
      for(const p of chunk){
        const v=p[key]
        if(v===null){keep.add(p);continue}
        if(!low || v<(low[key]??Infinity)) low=p
        if(!high || v>(high[key]??-Infinity)) high=p
      }
      if(low) keep.add(low)
      if(high) keep.add(high)
    }
    for(let k=0;k<chunk.length;k++){
      const p=chunk[k], prev=selected[offset+k-1]
      if(p&&prev&&(p.sequence!==prev.sequence+1||p.t-prev.t>.05)){
        if(k>0) keep.add(prev);keep.add(p);keep.add({t:(prev.t+p.t)/2,i:null,u:null,power:null,sequence:prev.sequence})
      }
    }
    rows.push(...[...keep].sort((a,b)=>a.t-b.t))
  }
  return rows.sort((a,b)=>a.t-b.t)
}
function axisTicks(range: Range): number[] {
  const span = range[1] - range[0]
  if (!(span > 0)) return []
  const magnitude = 10 ** Math.floor(Math.log10(span / 7))
  const step = ([1, 2, 5, 10].find(n => n * magnitude >= span / 7) ?? 10) * magnitude
  const first = Math.ceil(range[0] / step - 1e-9)
  const last = Math.floor(range[1] / step + 1e-9)
  return Array.from({length: Math.max(0, last-first+1)}, (_, i) => Number(((first+i)*step).toPrecision(12)))
}
function stageAt(t: number, duration: number | undefined, phases: Phase[]): string | null {
  if (duration === undefined) return null
  if (t < 0) return 'До сигнала дуги'
  if (t > duration) return 'После сигнала дуги'
  const phase = phases.find((p, index) => t >= p.start && (t < p.end || (index === phases.length - 1 && t === p.end)))
  return phase ? phaseNames[phase.kind] : 'Фаза не определена'
}
function Graph({rows, range, phases, anomalies, power=false, syncId, duration}: {rows:DisplayPoint[];range:Range;phases:Phase[];anomalies:Anomaly[];power?:boolean;syncId?:string;duration?:number}){
  const ticks=axisTicks(range)
  return <div className={power?'h-[200px] w-full':'h-[390px] w-full'}>
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={rows} syncId={syncId} syncMethod="index" margin={{top:12,right:8,left:0,bottom:10}}>
        <CartesianGrid yAxisId="i" stroke={colors.grid} vertical={false}/>
        <XAxis type="number" dataKey="t" domain={range} ticks={ticks} interval={0} height={32} allowDataOverflow tickFormatter={(t:number)=>`${fmt(t,3)} с`} tick={{fill:colors.muted,fontSize:12}}/>
        <YAxis yAxisId="i" width={65} tickFormatter={(v:number)=>`${fmt(v,1)} ${power?'Вт':'А'}`} tick={{fill:colors.muted,fontSize:12}}/>
        {/* Preserve the same plot width, including a blank right axis on the power chart. */}
        <YAxis yAxisId="u" orientation="right" width={60} domain={power?[0,1]:undefined} tick={power?false:{fill:colors.muted,fontSize:12}} axisLine={!power} tickLine={!power} tickFormatter={(v:number)=>`${fmt(v,1)} В`}/>
        {phases.map(p=><ReferenceArea key={p.kind} yAxisId="i" x1={p.start} x2={p.end} fill={p.kind==='main'?colors.power:colors.i} fillOpacity={.06} stroke="none" ifOverflow="hidden"/>)}
        {anomalies.map(a=><ReferenceArea key={a.start} yAxisId="i" x1={a.start} x2={a.end} fill={colors.crit} fillOpacity={.17} stroke={colors.crit} ifOverflow="hidden"/>)}
        <Tooltip isAnimationActive={false} filterNull={false} cursor={{stroke:colors.muted,strokeDasharray:'4 3'}} content={({active,payload})=>{
          if(!active)return null
          const point=payload?.[0]?.payload as DisplayPoint|undefined
          if(!point)return null
          const stage=stageAt(point.t,duration,phases)
          const anomaly=anomalies.some(a=>point.t>=a.start&&point.t<=a.end)
          return <div className="min-w-[210px] rounded-[6px] bg-panel px-3 py-2 text-sm text-fg shadow-lg ring-1 ring-line">
            <div className="font-mono text-fg2">{fmt(point.t,3)} с</div>
            <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
              <dt className="text-primary">Ток</dt><dd className="text-right font-mono">{value(point.i,'А')}</dd>
              <dt className="text-volt">Напряжение</dt><dd className="text-right font-mono">{value(point.u,'В')}</dd>
              {duration!==undefined&&<><dt className="text-ok">Мощность</dt><dd className="text-right font-mono">{value(point.power,'Вт',1)}</dd></>}
            </dl>
            {stage&&<div className="mt-2 border-t border-line pt-2 text-fg2">{stage}</div>}
            {anomaly&&<div className="mt-1 text-crit">Низкое напряжение</div>}
          </div>
        }}/>
        {power?<Line yAxisId="i" dataKey="power" name="I × U, Вт" stroke={colors.power} dot={false} connectNulls={false} isAnimationActive={false}/>:<><Line yAxisId="i" dataKey="i" name="Ток, А" stroke={colors.i} dot={false} connectNulls={false} isAnimationActive={false}/><Line yAxisId="u" dataKey="u" name="Напряжение, В" stroke={colors.u} dot={false} connectNulls={false} isAnimationActive={false}/></>}
      </ComposedChart>
    </ResponsiveContainer>
  </div>
}
function RawDetail({raw,plan,profile}:{raw:Raw;plan:Plan|null;profile:string}){
  const full:Range=[raw.points[0]?.t??0,raw.points.at(-1)?.t??raw.duration]
  const graphRef=useRef<HTMLElement>(null)
  const syncId=useId()
  const [zoom,setZoom]=useState<Range|null>(null)
  const [filtered,setFiltered]=useState(false)
  const [lo,setLo]=useState('')
  const [hi,setHi]=useState('')
  const range=zoom??full
  const isZoomed=range[0]!==full[0]||range[1]!==full[1]
  const resetZoom=()=>{setZoom(null);setLo('');setHi('')}
  const modeButton=(active:boolean)=>`rounded-[6px] px-3 py-1.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary ${active?'bg-primary-soft text-primary ring-1 ring-primary font-semibold':'text-fg2 hover:bg-panel'}`
  const rows=useMemo(()=>chartRows(raw.points,range,filtered),[raw.points,range[0],range[1],filtered])
  const phases=raw.cycle?.phases??[]
  const setRange=(a:number,b:number)=>{const start=Math.max(full[0],a),end=Math.min(full[1],b);if(!(end>start))return;setZoom([start,end]);setLo('');setHi('');graphRef.current?.scrollIntoView({behavior:'smooth',block:'start'})}
  const a=Number(lo.replace(',','.')),b=Number(hi.replace(',','.'))
  const canZoom=lo.trim()!==''&&hi.trim()!==''&&Number.isFinite(a)&&Number.isFinite(b)&&a<b&&a>=full[0]&&b<=full[1]
  const c=raw.cycle
  const metrics=[['Длительность сигнала',value(raw.duration,'с')],['Средний ток',value(raw.current.mean,'А')],['Среднее напряжение',value(raw.voltage.mean,'В')],['Среднее I × U',value(raw.power.mean,'Вт',1)],['Электрическая энергия (оценка)',value(raw.energyJ===null?null:raw.energyJ/1000,'кДж')],['Частота регистрации',value(raw.frequency,'Гц',1)]]
  return <>
    <section className={section}>
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-6">{metrics.map(([n,v])=><div key={n}><div className="text-xs text-muted">{n}</div><div className="mt-1 font-mono text-lg font-semibold text-fg">{v}</div></div>)}</div>
      <p className="mt-3 text-xs text-muted">Сопоставление по {raw.association==='utc_estimate'?'времени измерения':'времени приёма пакетов'} и границам сигнала дуги; предварительное, без прямого ID дуги. I × U рассчитано по аналоговым каналам, не является потребляемой мощностью.</p>
      {raw.energyJ!==null&&<p className="mt-1 text-xs text-muted">Интегрирование только по достоверным соседним отсчётам: {value(raw.coveredSeconds,'с')} из {value(raw.duration,'с')}.</p>}
    </section>
    <section ref={graphRef} className={`${section} scroll-mt-24`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="label text-[16px] text-fg">Циклограмма сварки</h2>
        <div className="flex flex-wrap items-center gap-2">
          <div role="group" aria-label="Обработка измерений" className="flex items-center gap-1 rounded-[7px] bg-panel2 p-1">
            <button className={modeButton(!filtered)} type="button" aria-pressed={!filtered} onClick={()=>setFiltered(false)}>Без фильтра</button>
            <button className={modeButton(filtered)} type="button" aria-pressed={filtered} onClick={()=>setFiltered(true)}>С фильтром</button>
          </div>
          <button className={`${button} disabled:opacity-40`} type="button" onClick={()=>setRange(0,raw.duration)} disabled={range[0]===0&&range[1]===raw.duration}>Только дуга</button>
          <button className={`${button} disabled:opacity-40`} type="button" onClick={resetZoom} disabled={!isZoomed}>Сброс масштаба</button>
        </div>
      </div>
      <p className="mt-2 text-xs text-muted">{filtered?'С фильтром: значения после фильтра узла.':'Без фильтра: калиброванные измерения до фильтра узла.'} Мощность на графике рассчитана по выбранным значениям. Сводные показатели и распознанные фазы при переключении не меняются.</p>
      <p className="mt-2 text-sm text-fg2"><span className="text-primary">Ток, А</span> · <span style={{color:colors.u}}>Напряжение, В</span> · красный фон — обнаруженное отклонение. 0 с — первый отсчёт сигнала дуги.</p>
      <Graph rows={rows} range={range} phases={phases} anomalies={raw.anomalies} syncId={syncId} duration={raw.duration}/>
      <p className="text-sm font-medium text-ok">Мощность I × U, Вт</p>
      <Graph rows={rows} range={range} phases={phases} anomalies={raw.anomalies} syncId={syncId} duration={raw.duration} power/>
      <div className="flex flex-wrap items-end gap-2"><label className="text-xs text-muted">От, с<input className="mt-1 block w-28 rounded bg-panel2 px-2 py-1.5 text-fg ring-1 ring-line" value={lo} placeholder={fmt(range[0])} onChange={e=>setLo(e.target.value)}/></label><label className="text-xs text-muted">До, с<input className="mt-1 block w-28 rounded bg-panel2 px-2 py-1.5 text-fg ring-1 ring-line" value={hi} placeholder={fmt(range[1])} onChange={e=>setHi(e.target.value)}/></label><button className={`${button} disabled:opacity-40`} disabled={!canZoom} type="button" onClick={()=>setRange(a,b)}>Масштаб</button><span className="text-xs text-muted">Показано {rows.length} точек · {fmt(range[0])}–{fmt(range[1])} с</span></div>
    </section>
    <section className={section}>
      <h2 className="label mb-2 text-[16px] text-fg">Изменение напряжения при начале дуги</h2>
      {raw.ignition?<>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 text-sm">
          {[["До сигнала (−0,5…−0,05 с)",value(raw.ignition.beforeVoltage,'В')],["После сигнала (0…0,1 с)",value(raw.ignition.afterVoltage,'В')],["Изменение медианы",`${raw.ignition.deltaVoltage>0?'+':''}${value(raw.ignition.deltaVoltage,'В')}`],["Мин–макс (±0,15 с)",formatRange(raw.ignition.minVoltage,raw.ignition.maxVoltage)+' В']].map(([n,v])=><div key={n}><div className="text-xs text-muted">{n}</div><div className="mt-1 font-mono font-semibold text-fg">{v}</div></div>)}
        </div>
        <button className={`${button} mt-3`} type="button" onClick={()=>setRange(-.5,.5)}>Показать начало на графике</button>
        <p className="mt-2 text-xs text-muted">Исследовательский признак по измеренному аналоговому напряжению, не регистрация высокочастотного импульса поджига. Не изменяет детекцию дуги.</p>
      </>:<p className="text-sm text-fg2">Недостаточно достоверной непрерывной предыстории при включённом источнике.</p>}
    </section>
    <section className={section}>
      <h2 className="label mb-3 text-[16px] text-fg">Восстановленные параметры циклограммы</h2>
      {c?<><div className="overflow-x-auto"><table className="w-full text-sm"><thead className="text-left text-muted"><tr><th className="py-2">Параметр</th><th>Технология</th><th>Факт (оценка)</th></tr></thead><tbody>{[
        ['Начальный ток','—',`${fmt(c.initialCurrent)} А (${fmt(c.initialPercent,1)}%)`],['Нарастание','—',value(c.riseSeconds,'с')],['Основной ток',plan?formatRange(plan.currentMin,plan.currentMax)+' А':'—',value(c.mainCurrent,'А')],['Основная фаза','—',value(c.mainSeconds,'с')],['Спад','—',value(c.fallSeconds,'с')],['Ток у окончания','—',`${fmt(c.finalCurrent)} А (${fmt(c.finalPercent,1)}%)`],['Напряжение (среднее)',plan?formatRange(plan.voltageMin,plan.voltageMax)+' В':'—',value(raw.voltage.mean,'В')],['Продувка до / после','—','Нет измерительного канала']
      ].map(([label,p,f])=><tr key={label} className="border-t border-line"><td className="py-2 text-fg2">{label}</td><td>{p}</td><td className="font-mono text-fg">{f}</td></tr>)}</tbody></table></div><p className="mt-2 text-xs text-muted">Токи у границ сигнала — оценки по наблюдаемым отсчётам, не считанные уставки. Длительности нарастания и спада оценены линейной аппроксимацией.</p><div className="mt-4 overflow-x-auto"><table className="w-full text-sm"><thead className="text-left text-muted"><tr><th className="py-2">Фаза</th><th>От–до, с</th><th>Длительность, с</th><th>Ток ср., А</th><th>Мин–макс, А</th><th>Напряжение ср., В</th></tr></thead><tbody>{phases.map(p=><tr key={p.kind} className="border-t border-line"><td className="py-2"><button className="text-primary underline" type="button" onClick={()=>setRange(p.start-.2,p.end+.2)}>{phaseNames[p.kind]}</button></td><td>{fmt(p.start)}–{fmt(p.end)}</td><td>{fmt(p.end-p.start)}</td><td>{fmt(p.current.mean)}</td><td>{formatRange(p.current.min,p.current.max)}</td><td>{fmt(p.voltage.mean)}</td></tr>)}</tbody></table></div><p className="mt-2 text-xs text-muted">Отдельное удержание начального или конечного тока показывается только при наличии распознаваемого участка.</p></>:<p className="text-fg2">{profile==='tig_dc'?'Однозначная циклограмма постоянного тока не восстановлена. Возможны другая форма процесса или недостаточные данные.':'Для восстановления фаз выбери подтверждённый профиль процесса. Универсальный профиль отображает только измеренные характеристики.'}</p>}
    </section>
    <section className={section}><h2 className="label mb-3 text-[16px] text-fg">Аномальные участки</h2>{raw.anomalies.length?raw.anomalies.map(x=><div key={x.start} className="flex flex-wrap items-center justify-between gap-3 border-t border-line py-3"><div><div className="font-semibold text-crit">Низкое напряжение при сохранении тока</div><p className="text-sm text-fg2">{fmt(x.start)}–{fmt(x.end)} с · минимум {value(x.minVoltage,'В')} · ток ср. {value(x.meanCurrent,'А')}</p><p className="text-xs text-muted">Возможное КЗ; требуется подтверждение. Экспериментальный критерий TIG DC: U &lt; 3 В при I ≥ 50% основного тока не менее 0,1 с.</p></div><button className={button} type="button" onClick={()=>setRange(x.start-1,x.end+1)}>Показать на графике</button></div>):<p className="text-fg2">{c?'По экспериментальному критерию низкого напряжения аномалии не найдены. Это не заключение о качестве шва.':'Анализ аномалий для этого сигнала не выполнен.'}</p>}</section>
    <section className={section}><h2 className="label mb-3 text-[16px] text-fg">Стабильность и качество измерений</h2><div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[['Измерений',fmt(raw.count,0)],['Пар с валидными каналами',fmt(raw.validCount,0)],['Разрывы > 50 мс / sequence',fmt(raw.gaps,0)],['Пропущенные sequence',fmt(raw.missingSequence,0)],['Макс. интервал',value(raw.maxGapMs,'мс')],['Ток RMS (по отсчётам)',value(raw.current.rms,'А')],['Мин–макс тока',formatRange(raw.current.min,raw.current.max)+' А'],['Мин–макс напряжения',formatRange(raw.voltage.min,raw.voltage.max)+' В'],['Разброс тока (σ)',value(raw.current.std,'А')],['Разброс напряжения (σ)',value(raw.voltage.std,'В')]].map(([n,v])=><div key={n}><div className="text-xs text-muted">{n}</div><div className="font-mono text-fg">{v}</div></div>)}</div><p className="mt-3 break-all text-xs text-muted">Запуск {raw.bootId} · sequence {raw.firstSequence}–{raw.lastSequence}. Непрерывная нумерация не гарантирует равномерность измерений.</p></section>
  </>
}
export function ArcAnalysis({arcId,sessionId,equipmentId}:{arcId:number;sessionId:number;equipmentId:number}){
  const [profile,setProfile]=useState('generic')
  const q=useQuery({queryKey:['arcs','analysis',arcId,profile],queryFn:async()=>(await api.get<Detail>(`/arcs/${arcId}/analysis/`,{params:{profile,session:sessionId}})).data})
  if(q.isPending)return <SkeletonRows rows={6}/>
  if(q.isError)return <ErrorState error={q.error} onRetry={()=>void q.refetch()}/>
  const d=q.data
  if(d.sessionId!==sessionId||d.equipmentId!==equipmentId)return <p className={section}>Дуга не относится к выбранному сеансу.</p>
  const fallback=d.fallback?.points??[]
  const start=Date.parse(d.startedAt)
  const fallbackRows=fallback.map((p,i)=>({t:(p.t-start)/1000,i:p.i,u:p.u,power:null,sequence:i}))
  const domain:Range=[fallbackRows[0]?.t??0,Math.max((fallbackRows[0]?.t??0)+.001,fallbackRows.at(-1)?.t??1)]
  return <div className="flex flex-col gap-4">
    <header className={section}><div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="font-cond text-[28px] font-semibold text-fg">Анализ сварочной дуги №{d.arcId}</h2><p className="text-sm text-fg2">Сеанс №{d.sessionId} · {d.equipment} · {d.method}</p></div><label className="text-xs text-muted">Профиль анализа<select className="mt-1 block rounded bg-panel2 px-3 py-2 text-sm text-fg ring-1 ring-line" value={profile} onChange={e=>setProfile(e.target.value)}><option value="generic">Общий электрический анализ</option>{d.process==='tig'&&<option value="tig_dc">TIG DC (подтверждено оператором)</option>}</select></label></div><dl className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">{[['Сварщик',d.welder||'Не определён'],['Дата',formatDay(d.startedAt,false)],['Начало / окончание',`${formatTime(d.startedAt,true)} / ${d.finishedAt?formatTime(d.finishedAt,true):'—'}`],['Технология',d.plan?`${d.plan.cardNo} · ред. ${d.plan.revision} · проход ${d.plan.passNo}`:d.card?`${d.card.number} · ред. ${d.card.revision} · проход не определён`:'Без привязки к проходу'],['Деталь',d.part??'—'],['Операция',d.operation??'—'],['Шов',d.seam??'—']].map(([n,v])=><div key={n}><dt className="text-xs text-muted">{n}</dt><dd className="mt-1 text-fg">{v}</dd></div>)}</dl></header>
    {d.plan&&<section className={section}><h2 className="label mb-2 text-[16px] text-fg">Требования технологической карты</h2><div className="grid grid-cols-2 gap-3 lg:grid-cols-4 text-sm">{[['Ток',formatRange(d.plan.currentMin,d.plan.currentMax)+' А'],['Напряжение',formatRange(d.plan.voltageMin,d.plan.voltageMax)+' В'],['Импульс',value(d.plan.pulseCurrent,'А')+' / '+value(d.plan.pulseTime,'с')],['Пауза',value(d.plan.pauseCurrent,'А')+' / '+value(d.plan.pauseTime,'с')]].map(([n,v])=><div key={n}><div className="text-muted">{n}</div><div>{v}</div></div>)}</div></section>}
    {d.raw?<RawDetail key={`${arcId}-${profile}`} raw={d.raw} plan={d.plan} profile={profile}/>:<section className={section}><h2 className="label text-[16px] text-fg">Агрегированная телеметрия</h2><p className="my-2 text-sm text-warn">{reasons[d.reason??'']??'Исходный поток недоступен.'} Восстановление фаз и аномалий не выполняется.</p>{fallbackRows.length>0?<Graph rows={fallbackRows} range={domain} phases={[]} anomalies={[]}/>:<p className="text-fg2">Нет измерений для отображения.</p>}</section>}
    <p className="text-xs text-muted">Версия анализа: {d.version}. Уставки источника не считываются.</p>
  </div>
}

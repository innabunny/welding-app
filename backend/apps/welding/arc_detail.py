"""DRF read model for a recorded arc; no changes to historical records."""
import re
from .arc_analysis import MAX_ROWS, VERSION, Sample, associate, analyze_match
from .clickhouse import get_client
from .samples import read_arc_samples


def plan_values(arc):
    p = arc.pass_run.planned_pass if arc.pass_run else None
    if p is None:
        return None
    fields = ('current_min','current_max','voltage_min','voltage_max','pulse_current','pulse_time','pause_current','pause_time')
    return {'card_no':p.card.card_no,'revision':p.card.revision,'pass_no':p.no,
            **{f:float(getattr(p,f)) if getattr(p,f) is not None else None for f in fields}}


def arc_detail(arc, profile):
    session=arc.session
    # Use the node recorded in the historical HTTP session ID, not today's assignment.
    match=re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9.-]{0,49})-\d{13}',session.external_id or '')
    node=match.group(1) if match else None
    method=session.operation_run.card.method if session.operation_run else session.equipment.method
    result={'version':VERSION,'profile':profile,'method':method.name,'process':method.process,
            'arc_id':arc.id,'session_id':session.id,'equipment_id':session.equipment_id,
            'equipment':session.equipment.name,'welder':session.welder_name,
            'started_at':arc.started_at,'finished_at':arc.finished_at,'node':node,
            'plan':plan_values(arc),'source_setpoints':None,'raw':None,'fallback':None,
            'reason':None}
    op = session.operation_run
    result['part'] = str(op.weld.instance) if op else None
    result['operation'] = str(op.operation) if op else None
    result['seam'] = op.weld.seam.number if op else None
    result['card'] = {'number':op.card.card_no,'revision':op.card.revision} if op else None
    if not arc.finished_at:
        result['reason']='open_arc'
        return result
    start,end=arc.started_at.timestamp(),arc.finished_at.timestamp()
    if not node:
        result['reason']='unknown_node'
    elif end-start>1200:
        result['reason']='too_long'
    else:
        ch=get_client()
        if not ch.execute('EXISTS TABLE welding.raw_samples')[0][0]:
            result['reason']='no_table'
        else:
            rows=ch.execute('''SELECT boot_id,sequence,i_us,toUnixTimestamp64Milli(received_at),utc_ms,
                if(valid_i=1,current_a,NULL),if(valid_u=1,voltage_v,NULL),
                if(valid_i=1,filtered_i,NULL),if(valid_u=1,filtered_u,NULL),source_on,arc
                FROM welding.raw_samples FINAL WHERE node=%(node)s AND
                received_at >= fromUnixTimestamp64Milli(%(lo)s) AND received_at < fromUnixTimestamp64Milli(%(hi)s)
                ORDER BY boot_id,sequence LIMIT %(limit)s''',
                {'node':node,'lo':int((start-6)*1000),'hi':int((end+6)*1000),'limit':MAX_ROWS+1})
            if len(rows)>MAX_ROWS:
                result['reason']='too_long'
            else:
                points=[Sample(b,s,t/1e6,r/1000,None if utc is None else utc/1000,i,u,fi,fu,so,a)
                        for b,s,t,r,utc,i,u,fi,fu,so,a in rows]
                association=associate(points,start,end)
                if association:
                    # Reject a raw run that could also be assigned to a neighbouring
                    # recorded arc on the same equipment (including another session).
                    from datetime import timedelta
                    nearby=arc.__class__.objects.filter(session__equipment_id=session.equipment_id,
                        started_at__gte=arc.started_at-timedelta(seconds=6),
                        started_at__lte=arc.started_at+timedelta(seconds=6),
                        finished_at__isnull=False).exclude(pk=arc.pk)
                    group,a,b,kind=association
                    clock=lambda p: p.utc if kind=='utc_estimate' else p.received
                    ambiguous=any(abs(clock(group[a])-other.started_at.timestamp())<=3 and
                                  abs(clock(group[b-1])-other.finished_at.timestamp())<=3 for other in nearby)
                    if ambiguous:
                        result['reason']='unmatched'
                    else:
                        result['raw']=analyze_match(association,profile)
                else:
                    result['reason']='unmatched' if points else 'no_samples'
    if result['raw'] is None:
        result['fallback']=read_arc_samples(arc.id,2000)
    return result

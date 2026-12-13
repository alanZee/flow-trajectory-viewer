"""Local, read-only viewer for flow-trajectories-v1 packs."""
from pathlib import Path
from functools import partial
import json
from zipfile import BadZipFile
import numpy as np
import streamlit as st
from plotting import (plt, viewer_local, MODEL_ORDER, LABELS, QUANTITIES, display, matrix, trajectory,
                      paper_case_label, paper_case_order, publication_title, export_figure, clock_label)

from comparison_pack import load_import
from examples.make_demo import demo

GROUPS = viewer_local.GROUPS if viewer_local else {}
STATUS={0:'Not executed',-1:'Nonfinite prediction',-2:'Run failed',-3:'Metric computation failed'}


def local_path(root, relative, *, prediction=False):
    if viewer_local is None:
        raise ValueError("Configure a local dataset or use the upload control.")
    return viewer_local.local_path(root, relative, prediction=prediction)

def has_capture(root,info):
    return bool(info.get('file') and not str(info.get('status','')).startswith(('PENDING','NOT_APPLICABLE'))
                and local_path(root,info['file'],prediction=True).is_file())


def available_models(root,cases,order):
    return [name for name in order if any(has_capture(root,c.get('models',{}).get(name,{})) for c in cases)]


def read_npz(root,relative,*,prediction=False):
    with np.load(local_path(root,relative,prediction=prediction),allow_pickle=False) as z:
        return {k:z[k] for k in z.files}


def load_reference(root,case):
    relative=case.get('reference')
    if not relative or not local_path(root,relative).is_file():
        return None
    ref=read_npz(root,relative)
    expected=np.arange(1,int(case['planned_steps'])+1)
    if not np.array_equal(ref['steps'],expected):raise ValueError('Reference steps must be planned 1..N.')
    if len(ref['times'])!=len(expected) or len(ref['velocity'])!=len(expected):raise ValueError('Reference time/velocity axis mismatch.')
    return ref


def short_status(info, fallback='Not available'):
    status=str(info.get('status') or '').upper()
    if status.startswith('NOT_APPLICABLE'):return 'Not applicable'
    if status=='HOLD_PROTOCOL_MISMATCH':return 'Protocol\nhold'
    if status.startswith('PENDING'):return 'Pending'
    if status=='FAILED_VALIDATION':return 'Validation\nfailed'
    if 'NONFINITE' in status:return 'Nonfinite\nprediction'
    if 'FAIL' in status:return 'Run failed'
    if 'MISSING' in status:return 'Artifact missing'
    return fallback


def frame_time(ref, step):
    if ref is None or not 0 <= step <= len(ref["times"]):
        return None
    return ref["history_times"][-1] if step == 0 else ref["times"][step-1]


def clock_for(ref, step):
    time = frame_time(ref, step)
    return clock_label(step, time) if time is not None else None


def failure_summary(pred):
    failed=np.flatnonzero(pred['status']<0)
    if not len(failed):return None
    j=int(failed[0]);step=int(pred['steps'][j]);t=float(pred['times'][j])
    message=STATUS.get(int(pred['status'][j]),'Failed output')
    remaining=int(np.count_nonzero(pred['status'][j+1:]==0))
    return f"{message} at {clock_label(step,t)}; {remaining} later outputs not computed."


def at_step(root,case,ref,name,step,mode,loaded):
    info=case.get('models',{}).get(name,{}) if name!='reference' else case
    status=str(info.get('status') or '').upper()
    if status.startswith('NOT_APPLICABLE'):return None,'Not applicable'
    if ref is None:return None,short_status(info,'Reference\nunavailable')
    if step<1 or step>int(case['planned_steps']):return None,'Outside planned\nwindow'
    idx=step-1;t=float(ref['times'][idx]);caption=clock_for(ref,step)
    if name=='reference':
        if ref['velocity'] is None:
            return None, 'Reference unavailable'
        return display(ref['velocity'][idx],case,ref,mode,ref['velocity'][idx]),caption
    if not info:return None,'Not available'
    if status.startswith('PENDING'):return None,'Pending'
    if not info.get('file'):return None,short_status(info)
    if name not in loaded:
        if not local_path(root, info['file'], prediction=True).is_file():
            return None, 'Artifact missing'
        loaded[name] = read_npz(root, info['file'], prediction=True)
    pred=loaded[name]
    where=np.flatnonzero(pred['steps']==step)
    if len(where)!=1:return None,'Missing output'
    j=int(where[0]);state=int(pred['status'][j])
    if state==0:
        note=failure_summary(pred)
        return None,('Rollout\nstopped' if note else STATUS[state])
    if state in (-2,-3):return None,STATUS[state]
    if state not in (1,-1):return None,f'Unknown status\n{state}'
    if not np.isclose(float(pred['times'][j]),t,rtol=1e-10,atol=1e-10):
        return None,'Time mismatch'
    a=pred['velocity'][j]
    truth = ref['velocity']
    if mode == 'error' and truth is None:
        return None, 'Reference unavailable'
    panel=display(a,case,ref,mode,truth[idx] if truth is not None else None)
    if state==-1:caption+='\nNonfinite prediction'
    return panel,caption


def percent_step(n,percent):
    return 1+int(np.floor((n-1)*percent/100.+.5))


def reset_colors():
    for k,v in {'scale':'auto','symmetric':False,'manual':False,
                'color_min_text':'0','color_max_text':'1'}.items():st.session_state[k]=v


def options(mode):
    for key,value in {'scale':'auto','symmetric':False,'manual':False}.items():
        st.session_state.setdefault(key,value)
    st.session_state.setdefault('color_min_text', f"{st.session_state.get('color_min', 0):g}")
    st.session_state.setdefault('color_max_text', f"{st.session_state.get('color_max', 1):g}")
    st.sidebar.subheader('Color scale')
    st.sidebar.button('Restore automatic limits',on_click=reset_colors)
    scale=st.sidebar.selectbox('Normalization',['auto','linear','log','symlog'],key='scale')
    logarithmic = scale == 'log' or (scale == 'auto' and mode == 'error')
    symmetric=st.sidebar.checkbox('Symmetric about zero',key='symmetric',disabled=logarithmic)
    manual=st.sidebar.checkbox('Manual limits',key='manual')
    with st.sidebar.form('manual_color_range', border=False):
        low=st.text_input('Color minimum',key='color_min_text',disabled=not manual)
        high=st.text_input('Color maximum',key='color_max_text',disabled=not manual)
        st.form_submit_button('Apply color limits',disabled=not manual)
    st.sidebar.caption(
        'Auto normalization uses log for error, SymLog for divergence, and linear otherwise. '
        'Automatic limits for u, v, velocity magnitude, and vorticity use the shared '
        'reference. Streamline colors and the upper limit for velocity error '
        'magnitude use the reference velocity magnitude. Divergence uses the finite '
        'values shown. Gold marks values above the range. Exact zero is white '
        'for error fields and log-scaled magnitudes. Blue marks positive values '
        'below the log range. Signed fields use a linear or SymLog scale.'
    )
    limits=None
    if manual:
        try:
            limits=(float(low),float(high))
        except ValueError as exc:
            raise ValueError('Enter a number for both color limits.') from exc
    return dict(scale=scale,symmetric=symmetric and not logarithmic,manual=limits)


def main():
    st.set_page_config(page_title='Flow trajectory viewer',layout='wide')
    st.title('Flow trajectory viewer')
    picked = st.sidebar.selectbox('Dataset', [*GROUPS, 'Example', 'Import data'],
                                 index=1 if len(GROUPS) > 1 else 0)
    imported = picked not in GROUPS
    dataset = None
    if imported:
        if picked == 'Example':
            imported_file = demo()
            identity = 'bundled-example'
        else:
            uploaded = st.sidebar.file_uploader('Upload comparison pack', type=['npz'])
            if uploaded is None:
                st.info('Upload a comparison pack. The README explains the format; the example is ready to try.')
                return
            imported_file = uploaded
            identity = uploaded.file_id
        if st.session_state.get('imported_file_id') != identity:
            st.session_state.pop('imported_dataset', None)
            st.session_state['imported_dataset'] = load_import(imported_file)
            st.session_state['imported_file_id'] = identity
        dataset = st.session_state['imported_dataset']
        root = None
        meta = dataset.metadata
        cases = meta['cases']
        split = 'test'
        split_label = 'Imported comparison'
        group = 'imported'
        scope = f'import_{identity}'
        base_order = meta['model_order']
        split_models = base_order
        model_labels = meta['model_labels']
        choices = cases
        label = lambda item: item['label']
        load_case = lambda case: dataset.fields[case['id']]
    else:
        group = picked
        root = GROUPS[group]
        manifest = root/'manifest.json'
        if not manifest.exists():
            st.info(f'Group {group}: trajectory manifest pending.')
            return
        meta = json.loads(manifest.read_text())
        if meta.get('schema') != 'flow-trajectories-v1':
            raise ValueError('Unsupported trajectory schema')
        cases = meta['cases']
        splits = [s for s in ('train', 'validation', 'test') if any(c['split'] == s for c in cases)]
        if not splits:
            st.info('No trajectory entries yet.')
            return
        delivered = {s: sum(
            1 for c in cases if c['split'] == s and c.get('reference')
            and local_path(root, c['reference']).is_file()
            for info in c.get('models', {}).values()
            if has_capture(root, info)
        ) for s in splits}
        default_split = splits.index('test') if group == 'A' and 'test' in splits else 0
        if group == 'A' and delivered.get('test', 0) and not st.session_state.get('a_test_delivered_seen', False):
            st.session_state['split_A'] = 'test'
            st.session_state['a_test_delivered_seen'] = True
        split_index = None if f'split_{group}' in st.session_state else default_split
        split = st.sidebar.selectbox('Split', splits, index=split_index, key=f'split_{group}')
        viewer_local.captions(st, group, split, cases, delivered, root)
        scope = f'{group}_{split}'
        choices = sorted((c for c in cases if c['split'] == split), key=paper_case_order)
        base_order = meta.get('model_order', MODEL_ORDER)
        comparisons = meta.get('comparison_models', {})
        model_order = [model for original in base_order for model in (original, *comparisons.get(original, ()))]
        split_models = available_models(root, choices, model_order)
        model_labels = LABELS
        split_label = {'train':'training set','validation':'validation set','test':'test set'}[split]
        label = lambda item: paper_case_label(item, numbered=True)
        load_case = lambda case: (load_reference(root, case), {})
    if not split_models:
        st.info('No saved model fields for this dataset and split.')
        return
    labels = {c['id']: label(c) for c in choices}
    quantity_names = [key for key in QUANTITIES if key != 'error' or not imported or dataset.has_reference]
    mode = st.sidebar.selectbox('Quantity', quantity_names, format_func=QUANTITIES.get)
    view=st.sidebar.radio('View',['Single step','Trajectory'])
    opts=options(mode)
    if view=='Single step':
        ids=st.multiselect('Cases',list(labels),default=list(labels)[:1],format_func=labels.get,key=f'cases_{scope}')
        default_models=[name for name in split_models if name in base_order]
        selected_names=st.multiselect('Models',split_models,default=default_models,format_func=model_labels.get,key=f'models_{scope}')
        names = selected_names if imported else [name for name in split_models if name in selected_names]
        if not ids or not names:
            st.info('Select at least one case and model.')
            return
        selected_cases = [next(case for case in choices if case['id'] == key) for key in ids]
        if not imported:
            selected_cases = [case for case in choices if case['id'] in ids]
        selection=st.radio('Time selection',['Output step','Progress percentage'],horizontal=True,key=f'time_selection_{scope}')
        if selection=='Output step':
            last_steps={labels[case['id']]: int(case['planned_steps']) for case in selected_cases}
            last_step=max(last_steps.values())
            common_last_step=min(last_steps.values())
            value=st.number_input('Output step (1-based)',min_value=1,value=1,step=1,key=f'output_step_{scope}')
            scope_note=f'Valid step range: 1–{last_step}.'
            if common_last_step < last_step:
                scope_note+=f' All selected cases cover steps 1–{common_last_step}.'
            st.caption(scope_note)
            if len(selected_cases)>1:
                st.caption('Last step by case: '+ ' · '.join(f'{label} {n}' for label,n in last_steps.items()))
            if value>last_step:
                st.warning(f'Step {value} is outside all selected cases. Enter a step from 1 to {last_step}.')
                return
        else:
            value=st.slider('Progress (%)',0.,100.,0.,step=.1,key=f'progress_{scope}')
            st.caption('0% = first planned prediction; 100% = last planned prediction. Nearest discrete step, half-up; never rescaled to an early-stopped output.')
        rows=[]
        for case in selected_cases:
            n=int(case['planned_steps']);step=int(value) if selection=='Output step' else percent_step(n,value)
            ref, loaded = load_case(case)
            panels = {}
            reference_names = ['reference'] if mode != 'error' and (not imported or ref['velocity'] is not None) else []
            for name in reference_names + names:
                panels[name]=at_step(root,case,ref,name,step,mode,loaded)
            for name,pred in loaded.items():
                if name not in names:
                    continue
                note=failure_summary(pred)
                if note:st.caption(f"{labels[case['id']]} | {model_labels[name]}: {note}")
            rows.append(dict(label=labels[case['id']],case=case,reference=ref,
                             clock=clock_for(ref,step),panels=panels))
        fig=matrix(rows,names,mode,opts,
                   f'{publication_title(mode)} | {split_label if imported else f"Group {group} {split_label}"}',
                   model_labels=model_labels if imported else None)
    else:
        cid=st.selectbox('Case',list(labels),format_func=labels.get,key=f'case_{scope}')
        case_scope=f'{scope}_{cid}'
        case=next(c for c in choices if c['id']==cid)
        case_models = ([name for name in split_models if name in case['models']] if imported
                       else available_models(root,[case],split_models))
        if not case_models:
            st.info('No saved model fields for this case.')
            return
        name=st.selectbox('Model',case_models,format_func=model_labels.get,key=f'model_{case_scope}')
        n=int(case['planned_steps'])
        ref, loaded = load_case(case)
        if ref is None:
            info=case.get('models',{}).get(name,{})
            st.info(str(info.get('status') or case.get('status') or 'Pending')+': '+str(info.get('reason') or case.get('reason') or 'Shared reference not delivered.'))
            return
        range_mode=st.radio('Range coordinate',['Output step','Physical time'],horizontal=True,key=f'range_mode_{case_scope}')
        if range_mode=='Physical time' and n>1:
            tmin,tmax=st.slider('Physical-time range',float(ref['times'][0]),float(ref['times'][-1]),(float(ref['times'][0]),float(ref['times'][-1])),format='%.6g',key=f'physical_range_{case_scope}')
            eligible=np.flatnonzero((ref['times']>=tmin)&(ref['times']<=tmax))+1
            if not len(eligible):st.info('No planned output lies in this physical-time range.');return
            first,last=int(eligible[0]),int(eligible[-1])
        elif n==1:first,last=1,1
        else:first,last=st.slider('Planned output-step range',1,n,(1,n),key=f'step_range_{case_scope}')
        count=min(28,last-first+1)
        steps=np.floor(np.linspace(first,last,count)+.5).astype(int)
        st.caption(f'{count} distinct planned steps in a 7 × 4 grid. Every panel shows its own time. Missing predictions are not replaced by repeated frames.')
        entries=[]
        for step in steps:
            entries.append(dict(model=model_labels[name],clock=clock_for(ref,int(step)),prediction=at_step(root,case,ref,name,int(step),mode,loaded),
                                reference=at_step(root,case,ref,'reference',int(step),mode if mode!='error' else 'speed',loaded)))
        if name in loaded:
            note=failure_summary(loaded[name])
            if note:st.caption(f"{model_labels[name]}: {note}")
        title_label=labels[cid].removesuffix(f' ({split_label})')
        fig=trajectory(entries,mode,opts,
                       f'{publication_title(mode)} | {title_label} | {model_labels[name]}' if imported else
                       f'{publication_title(mode)} | Group {group} {split_label} | {title_label} | {model_labels[name]}',
                       case=case,reference=ref)
    st.image(export_figure(fig,'png',dpi=144),width='stretch')
    file_quantity={'speed':'velocity_magnitude','error':'velocity_error_magnitude'}.get(mode,mode)
    file_view='single_step' if view=='Single step' else 'trajectory'
    mime_types={'png':'image/png','pdf':'application/pdf','svg':'image/svg+xml'}
    for column,fmt in zip(st.columns(3),('png','pdf','svg')):
        column.download_button(
            f'Download {fmt.upper()}',partial(export_figure,fig,fmt,dpi=300),
            file_name=f'flow_{group}_{split}_{file_view}_{file_quantity}.{fmt}',
            mime=mime_types[fmt],on_click='ignore')
    plt.close(fig)


if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,IndexError,BadZipFile,TypeError) as exc:
        st.error(f'Cannot display this selection: {exc}')

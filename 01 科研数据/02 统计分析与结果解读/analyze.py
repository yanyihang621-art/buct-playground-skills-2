"""Auditable continuous-endpoint group contrasts (Python 3.10+, NumPy, SciPy)."""
import csv, sys, json, sqlite3, hashlib, math, shutil, platform, html
from pathlib import Path
from collections import Counter, defaultdict
from itertools import combinations
from datetime import datetime, timezone
import numpy as np
import scipy
from scipy import stats

def check(ok,reason):
    if not ok: raise ValueError(reason)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(p,x):
    p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False,default=float),encoding="utf8")

def read(p,c):
    """Load tabular records and schema metadata from a read-only SQLite table or CSV file."""
    if "table" in c:
        with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True) as db:
            db.execute("PRAGMA query_only=ON")
            tbl_name=c["table"]
            check((tbl_name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),"missing table")
            quoted_tbl='"'+tbl_name.replace('"','""')+'"'
            query="SELECT * FROM "+quoted_tbl
            cursor=db.execute(query)
            headers=[col_desc[0] for col_desc in cursor.description]
            raw_rows=cursor.fetchall()
            src_meta=dict(sql=query,schema=db.execute("PRAGMA table_info("+quoted_tbl+")").fetchall(),sqlite=sqlite3.sqlite_version)
    else:
        with p.open(encoding=c.get("encoding","utf-8-sig"),newline="") as f:
            reader=csv.reader(f,delimiter=c.get("delimiter",","),strict=True)
            headers=next(reader,[])
            raw_rows=list(reader)
        src_meta=dict(columns=headers)
    check(len(headers)==len(set(headers)) and set([c["id"],c["group"],c["outcome"]])<=set(headers),"ambiguous or missing columns")
    check(all(len(row_vals)==len(headers) for row_vals in raw_rows),"ragged input")
    return [dict(zip(headers,row_vals)) for row_vals in raw_rows],src_meta

def prepare(rows,c):
    """Audit each input row, enforce dedup/pair rules, flag IQR outliers, and return group arrays."""
    key_buckets=defaultdict(list)
    audit_rows=[]
    for row_num,raw_row in enumerate(rows,1):
        rec_id,grp_label,raw_val=[raw_row[key] for key in [c["id"],c["group"],c["outcome"]]]
        entry=dict(row=row_num,id=rec_id,group=grp_label,raw=raw_val,action="include",flags=[])
        audit_rows.append(entry)
        if rec_id is None or not str(rec_id).strip(): entry["action"]="no_id"
        elif grp_label not in c["groups"]: entry["action"]="other_group"
        else: key_buckets[(rec_id,grp_label if c["design"]=="paired" else None)].append(entry)
        if entry["action"]!="include": continue
        if raw_val is None or str(raw_val).strip() in c["missing"]:
            entry["action"]="missing"
            continue
        try: num_val=float(raw_val)
        except (ValueError,TypeError): entry["action"]="invalid"; continue
        if not math.isfinite(num_val) or not c.get("minimum",-math.inf)<=num_val<=c.get("maximum",math.inf):
            entry["action"]="invalid"
        else: entry["value"]=num_val
    for dup_group in key_buckets.values():
        if len(dup_group)<2: continue
        all_identical=all(rows[entry["row"]-1]==rows[dup_group[0]["row"]-1] for entry in dup_group)
        should_collapse=all_identical and c["dedup"]=="equal_first"
        for pos,entry in enumerate(dup_group):
            entry["flags"].append("repeat")
            entry["prior"]=entry["action"]
            if not should_collapse:entry["action"]="conflict"
            elif pos:entry.update(action="duplicate",peer=dup_group[0]["row"])
    if c["design"]=="paired":
        id_counts=Counter(entry["id"] for entry in audit_rows if entry["action"]=="include")
        for entry in audit_rows:
            if entry["action"]=="include" and id_counts[entry["id"]]!=2:entry["action"]="incomplete_pair"
    group_arrays=[]
    for grp_label in c["groups"]:
        grp_members=sorted([entry for entry in audit_rows if entry["group"]==grp_label and entry["action"]=="include"],key=lambda entry:str(entry["id"]))
        arr=np.asarray([entry["value"] for entry in grp_members])
        if len(arr)>=4:
            q_low,q_high=np.quantile(arr,[.25,.75])
            for entry in grp_members:
                if not q_low-1.5*(q_high-q_low)<=entry["value"]<=q_high+1.5*(q_high-q_low):entry["flags"].append("IQR_keep")
        group_arrays.append(arr)
    return group_arrays,audit_rows

def normal(x):
    """Run Shapiro-Wilk normality check when sample size is in [3, 5000] and non-constant."""
    if not 3<=len(x)<=5000 or np.ptp(x)==0:return None
    return dict(zip(["W","p"],stats.shapiro(x)))

def describe(x,alpha):
    """Compute descriptive statistics and optional t-based mean CI for a numeric vector."""
    summary=dict(n=len(x))
    if not len(x):return summary
    summary.update(mean=np.mean(x),min=min(x),max=max(x),shapiro=normal(x))
    summary.update(zip(["q1","median","q3"],np.quantile(x,[.25,.5,.75])))
    summary["iqr"]=summary["q3"]-summary["q1"]
    if len(x)>1:
        summary["sd"]=np.std(x,ddof=1)
        if summary["sd"]>0:
            summary["mean_ci_t"]=list(stats.t.interval(1-alpha,len(x)-1,loc=summary["mean"],scale=stats.sem(x)))
            if len(x)>2:summary["skew"]=stats.skew(x,bias=False)
    return summary

def compare(a,b,paired,alpha,m,method):
    """Estimate signed contrast (a - b), CI, standardized effect, and optional rank test."""
    if min(len(a),len(b))<2:return dict(reason="insufficient observations")
    if paired:
        diffs=a-b
        dof=len(diffs)-1
        std_err=stats.sem(diffs)
        sd_scale=np.std(diffs,ddof=1)
    else:
        var_a,var_b=np.var(a,ddof=1),np.var(b,ddof=1)
        if min(var_a,var_b)==0:return dict(reason="constant group")
        se2_a,se2_b=var_a/len(a),var_b/len(b)
        dof=(se2_a+se2_b)**2/(se2_a*se2_a/(len(a)-1)+se2_b*se2_b/(len(b)-1))
        std_err=math.sqrt(se2_a+se2_b)
        sd_scale=math.sqrt(((len(a)-1)*var_a+(len(b)-1)*var_b)/(len(a)+len(b)-2))
    if not std_err:return dict(reason="zero difference variance")
    est_diff=float(np.mean(a-b) if paired else np.mean(a)-np.mean(b))
    t_stat=est_diff/std_err
    p_val=float(2*stats.t.sf(abs(t_stat),dof))
    # Cross-check the signed contrast against SciPy's independent implementation.
    ref_test=stats.ttest_rel(a,b) if paired else stats.ttest_ind(a,b,equal_var=False)
    check(np.allclose([t_stat,p_val],[ref_test.statistic,ref_test.pvalue],rtol=1e-9,atol=1e-13),"test crosscheck")
    margin=stats.t.isf(alpha/(2*m),dof)*std_err
    conf_int=[est_diff-margin,est_diff+margin]
    payload=dict(method="paired t" if paired else "Welch t",difference=est_diff,se=std_err,df=dof,t=t_stat,p=p_val,
                 p_bonferroni=min(1,p_val*m),ci=conf_int,confidence=1-alpha/m,standardized=est_diff/sd_scale,
                 standardizer="dz" if paired else "pooled SD (Cohen d)",excludes_zero=bool(conf_int[0]>0 or conf_int[1]<0))
    if abs(p_val*m-alpha)>1e-10:
        check(payload["excludes_zero"]==(p_val*m<alpha),"CI and adjusted p disagree")
    if method=="rank":
        if paired:
            rank_test=stats.wilcoxon(diffs,alternative="two-sided",zero_method="wilcox")
            payload["rank"]=dict(method="Wilcoxon",statistic=rank_test.statistic,p=rank_test.pvalue)
        else:
            rank_test=stats.mannwhitneyu(a,b,alternative="two-sided")
            payload["rank"]=dict(method="Mann-Whitney",U=rank_test.statistic,p=rank_test.pvalue,
                                 rank_biserial=2*rank_test.statistic/(len(a)*len(b))-1)
        payload["rank"]["p_bonferroni"]=min(1,rank_test.pvalue*m)
        payload["mean_analysis"]="sensitivity only; CI targets mean, not ranks"
    return payload

def plot(path,data,labels,unit,paired):
    """Render an inline SVG strip plot (with paired subject connectors when applicable)."""
    all_vals=[float(val) for grp_vals in data for val in grp_vals]
    if not all_vals:return
    v_min,v_max=min(all_vals),max(all_vals)
    def map_y(val):return 320-260*(val-v_min)/(v_max-v_min or 1)
    width=160*len(labels)+110
    svg_parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="390"><rect width="100%" height="100%" fill="white"/><text x="12" y="22">{html.escape(unit)}</text>']
    for tick in np.linspace(v_min,v_max,5) if v_min!=v_max else [v_min]:
        svg_parts.append(f'<path d="M85 {map_y(tick)}H{width}" stroke="#ddd"/><text x="4" y="{map_y(tick)}">{tick:.5g}</text>')
    if paired:
        for v_first,v_second in zip(*data):svg_parts.append(f'<path d="M160 {map_y(v_first)} L320 {map_y(v_second)}" stroke="#8294ab" opacity=".45"/>')
    for grp_idx,grp_vals in enumerate(data,1):
        svg_parts.append(f'<text x="{160*grp_idx}" y="357" text-anchor="middle">{html.escape(str(labels[grp_idx-1]))} (n={len(grp_vals)})</text>')
        for pt_idx,pt_val in enumerate(grp_vals):
            x_jitter=0 if paired else (pt_idx*37%71)-35
            svg_parts.append(f'<circle cx="{160*grp_idx+x_jitter}" cy="{map_y(pt_val)}" r="3" fill="#006e75" opacity=".6"/>')
    path.write_text("".join(svg_parts)+"</svg>",encoding="utf8")

def run(src,cfg,out):
    """Execute the full audit, estimation, optional plotting, and manifest workflow."""
    plan=json.loads(cfg.read_text(encoding="utf-8-sig"))
    grp_labels=plan["groups"]
    is_paired=plan["design"]=="paired"
    sig_alpha=plan["alpha"]
    check(0<sig_alpha<1 and len(grp_labels)==len(set(grp_labels))>=2 and (not is_paired or len(grp_labels)==2),"check groups/alpha")
    check(plan["design"] in ("paired","independent") and plan["method"] in ("mean","rank","describe"),"unsupported design")
    check(plan["unit"].strip() and plan["source"].strip() and plan["dedup"] in ("review","equal_first"),"rules")
    check(len({plan["id"],plan["group"],plan["outcome"]})==3,"field roles overlap")
    check(all(str(val).strip() not in {"0","0.0"} for val in plan["missing"]),"check zero sentinel")
    raw_rows,src_meta=read(src,plan)
    group_arrays,audit_rows=prepare(raw_rows,plan)
    if is_paired:
        included_ids=[{entry["id"] for entry in audit_rows if entry["action"]=="include" and entry["group"]==grp} for grp in grp_labels]
        check(included_ids[0]==included_ids[1] and len(included_ids[0])==len(group_arrays[0])==len(group_arrays[1]),"pair alignment")
    out.mkdir(parents=True,exist_ok=False)
    save(out/"audit.json",audit_rows)
    save(out/"fields.json",src_meta)
    shutil.copyfile(cfg,out/"plan.json")
    shutil.copyfile(__file__,out/"analyze.py")
    with (out/"included.csv").open("w",encoding="utf8",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["source_row","id","group","value"])
        writer.writerows([entry["row"],entry["id"],entry["group"],entry["value"]] for entry in audit_rows if entry["action"]=="include")
    action_counts=Counter(entry["action"] for entry in audit_rows)
    check(action_counts["include"]==sum(map(len,group_arrays)) and len(raw_rows)==sum(action_counts.values()),"accounting")
    report=dict(n_input=len(raw_rows),actions=action_counts,unit=plan["unit"],groups=[dict(label=grp,**describe(arr,sig_alpha)) for grp,arr in zip(grp_labels,group_arrays)],
                alpha=sig_alpha,primary=plan["method"],comparisons=[],outliers_retained=[entry["row"] for entry in audit_rows if "IQR_keep" in entry["flags"]])
    if is_paired: report["difference_diagnostics"]=describe(group_arrays[0]-group_arrays[1],sig_alpha)
    elif all(len(arr)>1 and np.ptp(arr)>0 for arr in group_arrays):
        if sum(np.var(abs(arr-np.median(arr))) for arr in group_arrays)>0:
            report["brown_forsythe"]=dict(zip(["F","p"],stats.levene(*group_arrays,center="median")))
        if len(grp_labels)>2 and plan["method"]!="describe":
            if plan["method"]=="rank": report["kruskal"]=dict(zip(["H","p"],stats.kruskal(*group_arrays)))
            else:
                grp_sizes=np.array(list(map(len,group_arrays)))
                inv_var_w=grp_sizes/np.array([np.var(arr,ddof=1) for arr in group_arrays])
                num_groups=len(grp_sizes)
                welch_s=sum((1-inv_var_w/sum(inv_var_w))**2/(grp_sizes-1))
                omnibus_test=stats.f_oneway(*group_arrays,equal_var=False)
                report["welch_anova"]=dict(F=omnibus_test.statistic,p=omnibus_test.pvalue,df1=num_groups-1,df2=(num_groups*num_groups-1)/(3*welch_s))
    if plan["method"]!="describe":
        for idx_a,idx_b in combinations(range(len(grp_labels)),2):
            report["comparisons"].append(dict(first=grp_labels[idx_a],second=grp_labels[idx_b],
                **compare(group_arrays[idx_a],group_arrays[idx_b],is_paired,sig_alpha,math.comb(len(grp_labels),2),plan["method"])))
    if plan.get("figure")=="strip":plot(out/"points.svg",group_arrays,grp_labels,plan["unit"],is_paired)
    save(out/"analysis.json",report)
    save(out/"run.json",dict(utc=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),
        scipy=scipy.__version__,numpy=np.__version__,source_sha256=sha(src),source=src.name,
        seed=plan.get("seed"),random_used=False,files={p.name:sha(p) for p in out.iterdir()}))
    print("verified",len(raw_rows),dict(action_counts))

if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))

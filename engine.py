from actions import protection_reason

def classify(row, total_mb):
    # Reference points are configurable design assumptions, not validated limits.
    samples = row['samples']
    mean = sum(samples)/len(samples) if samples else 0
    c = min(mean/20, 1)
    m = min(row['ram_mb']/max(total_mb*.10, 1), 1)
    persistence = sum(x >= 5 for x in samples)/len(samples) if samples else 0
    score = round(100*(.45*c+.35*m+.20*persistence), 1)
    protected = protection_reason(row['pid'], row['created'])
    ready = len(samples) >= 3
    level = 'Sampling' if not ready else 'High' if score >= 70 else 'Medium' if score >= 40 else 'Low'
    return dict(row, score=score if ready else None, level=level, protected=protected, mean_cpu=mean, persistence=persistence)

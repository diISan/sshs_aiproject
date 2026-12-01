"""모델 A와 같은 선택 규칙으로 DeepAA 원형 유형을 나눠 비교하는 실험이다.

    python scripts/models/run_deepaa.py                                  # 타자, 투수 × S, F 전체
    python scripts/models/run_deepaa.py --group hitter --version S --n-boot 10   # 빠른 확인

학습된 모델은 DEEPAA_CACHE(기본 ~/.cache/deepaa)에 캐시하고, 결과는 results/deepaa/와 data/processed/model/deepaa_*.csv에 저장한다.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from joblib import Memory, Parallel, delayed
from scipy.optimize import linear_sum_assignment, nnls
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deepaa as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FEAT = ROOT / 'data/processed/features'
OUT = ROOT / 'results/deepaa'
TAB, FIG = OUT / 'tables', OUT / 'figures'
MOD, DATA_OUT = ROOT / 'results/models', ROOT / 'data/processed/model'
memory = Memory(os.environ.get('DEEPAA_CACHE', str(Path.home() / '.cache/deepaa')), verbose=0)

# S는 시즌 합계 층, F는 플레이와 투구 층을 더한 묶음이며 리그를 합쳐 학습하므로 한 리그에만 있는 열은 뺀다.
FEATURES = {
    'hitter': {
        'S': ['so', 'ubb', 'ibb', 'hbp', 'single', 'double', 'triple', 'hr', 'sh', 'sf', 'gdp', 'babip',
              'sb_att', 'sb_succ'],
        'F_extra': ['pitches_pa', 'swing', 'whiff', 'foul_swing', 'called_take', 'first_swing',
                    'first_strike_seen', 'three_ball', 'two_strike_foul', 'bunt_att', 'gdp_opp_rate', 'xbt'],
    },
    'pitcher': {
        'S': ['so', 'ubb', 'ibb', 'hbp', 'single', 'xbh', 'hr', 'babip', 'wp', 'bk', 'ip_per_g', 'gs_share'],
        'F_extra': ['pitches_pa', 'swing', 'whiff', 'foul_swing', 'called_take', 'first_strike', 'three_ball',
                    'putaway', 'gdp_opp_rate'],
    },
}
KS = range(2, 9)
SEEDS = (0, 1, 2)
N_NULL = 3
MIN_STAB, MIN_GAIN = 0.7, 0.02


def feature_cols(group, version):
    """피처 묶음 이름에 맞는 백분위 열 목록을 돌려준다."""
    f = FEATURES[group]
    return f['S'] + (f['F_extra'] if version == 'F' else [])


def load(group, version):
    """규정 선수만 쓰고, 고른 열 중 하나라도 비어 있는 행(KBO 2019 타자, F의 플레이 기록 없는 시즌)은 뺀다."""
    df = pd.read_csv(FEAT / f'{group}_season.csv', low_memory=False, dtype={'player_id': str})
    cols = [c + '_pct' for c in feature_cols(group, version)]
    df = df[df['qualified'] == 1].dropna(subset=cols).reset_index(drop=True)
    # 백분위는 0~1 균등분포에 가까우므로 평균 0, 분산 1이 되게 옮긴다.
    X = ((df[cols].to_numpy() - 0.5) * np.sqrt(12)).astype(np.float32)
    return df, X


def to_pct(Xs):
    """표준화된 값을 균등 분포 가정으로 0~1 백분위 눈금에 되돌린다."""
    return np.clip(np.asarray(Xs) / np.sqrt(12) + 0.5, 0, 1)


@memory.cache
def fit_job(X_tr, X_va, k, seed, X_pred, hp):
    """DeepAA를 한 번 학습해 원형 가중치, 원형 프로필, 검증 지표를 돌려준다.

    hp는 하이퍼파라미터가 바뀌면 캐시를 새로 쓰도록 키에 넣는 인자다.
    """
    torch.set_num_threads(1)
    model, info = D.fit_deepaa(X_tr, X_va, k, seed)
    xv = D._t(X_va)
    return {'val_loss': info['val_loss'], 'epochs': info['epochs'],
            'val_r2': D.r2(X_va, model.reconstruct(xv).numpy()),
            'weights': model.weights(D._t(X_pred)).numpy(),
            'profiles': model.archetypes().numpy(),
            'state': {n: p.cpu() for n, p in model.state_dict().items()}}


@memory.cache
def linear_job(X_tr, X_va, k):
    """같은 k의 선형 원형 분석을 학습해 검증 복원 R²를 돌려준다."""
    torch.set_num_threads(1)
    Z = D.fit_linear_aa(X_tr, k, seed=0)
    A = D.linear_aa_weights(Z, X_va)
    return D.r2(X_va, (A @ Z).numpy())


def hp_key():
    """캐시 키에 넣을 하이퍼파라미터 묶음을 돌려준다."""
    return (D.HIDDEN, D.BETA, D.LAMBDA_AT, D.LR, D.WEIGHT_DECAY, D.MAX_EPOCHS, D.PATIENCE)


def split(n, rng, frac=0.2):
    """조기 종료용 검증 행을 무작위로 떼어 학습과 검증 인덱스를 돌려준다."""
    idx = rng.permutation(n)
    m = int(n * frac)
    return idx[m:], idx[:m]


def match(P, Q):
    """두 원형 프로필 집합을 헝가리안 매칭으로 짝짓고, 짝지은 원형 사이의 평균 절대 백분위 차이와 순서를 돌려준다."""
    cost = np.abs(to_pct(P)[:, None, :] - to_pct(Q)[None]).mean(-1)
    r, c = linear_sum_assignment(cost)
    return cost[r, c].mean(), c


def evaluate(df, X, n_boot, n_jobs):
    """k마다 주 모델(시드 3개), 귀무 데이터, 부트스트랩, 홀수와 짝수 시즌 분할을 학습하고 지표를 모은다."""
    n, hp = len(X), hp_key()
    rng = np.random.default_rng(0)
    tr, va = split(n, rng)
    odd = (df['season'] % 2 == 1).to_numpy()
    halves = {}
    for name, mask in [('odd', odd), ('even', ~odd)]:
        sub = np.flatnonzero(mask)
        a, b = split(len(sub), rng)
        halves[name] = (sub[a], sub[b])
    nulls = [np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])]) for _ in range(N_NULL)]
    boots = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        boots.append((idx, np.setdiff1d(np.arange(n), idx)))

    jobs, keys = [], []
    for k in KS:
        for s in SEEDS:
            keys.append((k, 'main', s)); jobs.append((X[tr], X[va], k, s, X))
        for r, Xn in enumerate(nulls):
            keys.append((k, 'null', r)); jobs.append((Xn[tr], Xn[va], k, 0, Xn[:1]))
        for b, (bi, oob) in enumerate(boots):
            keys.append((k, 'boot', b)); jobs.append((X[bi], X[oob], k, b, X))
        for name, (a, b) in halves.items():
            for s in SEEDS:
                keys.append((k, name, s)); jobs.append((X[a], X[b], k, s, X))
    print(f'  학습 {len(jobs)}회', flush=True)
    outs = Parallel(n_jobs=n_jobs, verbose=0)(delayed(fit_job)(*j, hp) for j in jobs)
    lin = Parallel(n_jobs=n_jobs)(delayed(linear_job)(X[tr], X[va], k) for k in KS)
    fits = dict(zip(keys, outs))

    def best(k, role):
        """시드 중 검증 손실이 가장 낮은 학습 결과를 고른다."""
        return min((fits[(k, role, s)] for s in SEEDS), key=lambda o: o['val_loss'])

    rows, mains = [], {}
    for k, lin_r2 in zip(KS, lin):
        m = mains[k] = best(k, 'main')
        lab = m['weights'].argmax(1)
        null_r2 = [fits[(k, 'null', r)]['val_r2'] for r in range(N_NULL)]
        b_ari = [adjusted_rand_score(lab, fits[(k, 'boot', b)]['weights'].argmax(1)) for b in range(n_boot)]
        b_mad = [match(m['profiles'], fits[(k, 'boot', b)]['profiles'])[0] for b in range(n_boot)]
        o, e = best(k, 'odd'), best(k, 'even')
        p = PCA(k - 1).fit(X[tr])
        rows.append({'k': k, 'val_R2': m['val_r2'], 'linearAA_val_R2': lin_r2,
                     'PCA_val_R2': D.r2(X[va], p.inverse_transform(p.transform(X[va]))),
                     'null_R2': np.mean(null_r2), 'null_sd': np.std(null_r2, ddof=1),
                     'gap': m['val_r2'] - np.mean(null_r2),
                     'boot_ARI': np.mean(b_ari), 'boot_profile_MAD': np.mean(b_mad),
                     'season_ARI': adjusted_rand_score(o['weights'].argmax(1), e['weights'].argmax(1)),
                     'season_profile_MAD': match(o['profiles'], e['profiles'])[0],
                     'min_type_share': np.bincount(lab, minlength=k).min() / n,
                     'max_weight_median': np.median(m['weights'].max(1)), 'epochs': m['epochs']})
    return pd.DataFrame(rows), mains


def choose(res):
    """결과를 보기 전에 정한 통과 기준(두 안정성 0.7 이상, 귀무 대비 차이가 표준편차의 2배 초과)으로 가장 작은 k부터 고른다.

    다음 k도 통과하고 검증 R²를 0.02 이상 올릴 때만 k를 늘린다.
    """
    ok = res[(res['boot_ARI'] >= MIN_STAB) & (res['season_ARI'] >= MIN_STAB) & (res['gap'] > 2 * res['null_sd'])]
    if ok.empty:
        return None
    r2 = res.set_index('k')['val_R2']
    passed = set(ok['k'])
    k = min(passed)
    while k + 1 in passed and r2[k + 1] - r2[k] >= MIN_GAIN:
        k += 1
    return k


def describe(row, cols, hi=0.65, lo=0.35):
    """원형 프로필에서 높음과 낮음에 해당하는 피처를 한 줄로 적는다."""
    h = [c for c in cols if row[c] >= hi]
    l = [c for c in cols if row[c] <= lo]
    return ('높음: ' + ', '.join(h) if h else '') + (' / ' if h and l else '') + ('낮음: ' + ', '.join(l) if l else '')


def wls_vertex(W, y, w):
    """y_i ≈ Σ_j W_ij r_j를 표본 가중 비음수 최소제곱으로 풀어 원형 꼭짓점의 값을 추정한다."""
    sw = np.sqrt(w)[:, None]
    return nnls(W * sw, y * sw[:, 0])[0]


def outcomes(df, W, group):
    """리그별 원형별 결과 분포를 꼭짓점 추정값(vertex)과 최대 가중치로 묶은 실제 합계(dominant) 두 방식으로 구한다."""
    rows = []
    for lg, g in df.groupby('league'):
        Wg = W[g.index]
        lab = Wg.argmax(1)
        if group == 'hitter':
            pa = g['PA'].to_numpy(float)
            bb = (g['n_ubb'] + g['n_ibb'] + g['n_hbp']).to_numpy(float)
            on1 = (g['n_single'] + g['n_ubb'] + g['n_ibb'] + g['n_hbp']).to_numpy(float)
            att = (g['sb'] + g['cs']).to_numpy(float)
            spec = {'K': (g['n_so'], pa), 'BB_HBP': (bb, pa), '1B': (g['n_single'], pa), '2B': (g['n_double'], pa),
                    '3B': (g['n_triple'], pa), 'HR': (g['n_hr'], pa), 'SB_att_per_on1': (att, on1),
                    'SB_success': (g['sb'], att)}
        else:
            tbf = g['TBF'].to_numpy(float)
            spec = {'K': (g['n_so'], tbf), 'BB_HBP': ((g['n_ubb'] + g['n_ibb'] + g['n_hbp']), tbf),
                    'HR': (g['n_hr'], tbf), 'IP_per_G': (g['IPouts'] / 3, g['G']), 'GS_share': (g['GS'], g['G'])}
        for how in ['vertex', 'dominant']:
            res = {}
            for name, (num, den) in spec.items():
                num, den = np.asarray(num, float), np.asarray(den, float)
                ok = den > 0
                if how == 'vertex':
                    res[name] = wls_vertex(Wg[ok], num[ok] / den[ok], den[ok])
                else:
                    res[name] = np.array([num[lab == j].sum() / max(den[lab == j].sum(), 1) for j in range(W.shape[1])])
            t = pd.DataFrame(res)
            if group == 'hitter':
                t.insert(6, 'out_in_play', 1 - t[['K', 'BB_HBP', '1B', '2B', '3B', 'HR']].sum(axis=1))
            t.insert(0, 'archetype', range(W.shape[1]))
            t.insert(0, 'estimate', how)
            t.insert(0, 'league', lg)
            t['n_dominant'] = np.bincount(lab, minlength=W.shape[1])
            rows.append(t)
    return pd.concat(rows).round(4)


def persistence(df, W):
    """다음 시즌 유지율(최대 가중치 원형이 같은 비율)과 가중치 유사도(1 − 총변동거리)를 우연 수준과 비교한다."""
    key = df[['league', 'player_id', 'season']].reset_index()
    nxt = key.assign(season=key['season'] - 1).rename(columns={'index': 'j'})
    pair = key.merge(nxt, on=['league', 'player_id', 'season'])
    i, j = pair['index'].to_numpy(), pair['j'].to_numpy()
    lab = W.argmax(1)
    share = np.bincount(lab) / len(lab)
    sim = 1 - 0.5 * np.abs(W[i] - W[j]).sum(1)
    rnd = np.random.default_rng(0).permutation(j)
    sim_rnd = 1 - 0.5 * np.abs(W[i] - W[rnd]).sum(1)
    return {'pairs': len(pair), 'same_dominant': (lab[i] == lab[j]).mean(), 'chance': (share ** 2).sum(),
            'weight_similarity': sim.mean(), 'weight_similarity_random_pair': sim_rnd.mean()}


def examples(df, W, size_col, n=4):
    """원형마다 가중치가 가장 큰 표본이 충분한 실제 선수-시즌을 예시로 고른다."""
    rows = []
    big = df[size_col] >= df[size_col].median()
    for a in range(W.shape[1]):
        for lg in ['KBO', 'MLB']:
            m = (big & (df['league'] == lg)).to_numpy()
            top = np.flatnonzero(m)[np.argsort(-W[m, a])][:n]
            rows.append({'archetype': a, 'league': lg, 'examples': ', '.join(
                f"{df.at[t, 'name']}({df.at[t, 'season']}, {W[t, a]:.2f})" for t in top)})
    return pd.DataFrame(rows)


def plot_selection(res, k_pick, tag):
    """k별 귀무 대비 차이, 두 안정성, 검증 R²를 그려 선택된 k를 표시한다."""
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    ax[0].plot(res['k'], res['val_R2'], 'o-', label='DeepAA')
    ax[0].plot(res['k'], res['linearAA_val_R2'], 's--', label='linear AA')
    ax[0].plot(res['k'], res['PCA_val_R2'], '^:', label='PCA (k-1 dims)')
    ax[0].plot(res['k'], res['null_R2'], 'x-', color='gray', label='DeepAA on null data')
    ax[0].set_ylabel('validation R²'); ax[0].legend(fontsize=8)
    ax[1].plot(res['k'], res['boot_ARI'], 'o-', label='bootstrap')
    ax[1].plot(res['k'], res['season_ARI'], 's-', label='odd/even seasons')
    ax[1].axhline(MIN_STAB, color='gray', ls=':'); ax[1].set_ylabel('ARI of dominant archetype'); ax[1].legend(fontsize=8)
    ax[2].plot(res['k'], res['boot_profile_MAD'], 'o-', label='bootstrap')
    ax[2].plot(res['k'], res['season_profile_MAD'], 's-', label='odd/even seasons')
    ax[2].set_ylabel('archetype profile difference (percentile)'); ax[2].legend(fontsize=8)
    for a in ax:
        a.set_xlabel('number of archetypes k'); a.grid(alpha=.3)
        if k_pick:
            a.axvline(k_pick, color='C3', alpha=.3, lw=6)
    fig.suptitle(f'DeepAA model selection: {tag}')
    fig.tight_layout()
    fig.savefig(FIG / f'selection_{tag}.png', dpi=150, bbox_inches='tight')
    plt.close(fig)


def plot_types(df, W, prof, cols, tag):
    """원형 가중치로 선수를 정다각형 안에 놓은 심플렉스 그림과 원형 프로필을 나란히 그린다."""
    import matplotlib.pyplot as plt
    k = W.shape[1]
    ang = np.pi / 2 + 2 * np.pi * np.arange(k) / k
    V = np.column_stack([np.cos(ang), np.sin(ang)]) if k > 2 else np.array([[-1, 0], [1, 0]])
    P = W @ V
    jitter = np.random.default_rng(0).normal(0, 0.03, len(P)) if k == 2 else 0
    fig, ax = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={'width_ratios': [1, 1.4]})
    for lg, c in [('MLB', 'C0'), ('KBO', 'C3')]:
        m = (df['league'] == lg).to_numpy()
        ax[0].scatter(P[m, 0], P[m, 1] + (jitter[m] if k == 2 else 0), s=3, alpha=.35, color=c, label=lg)
    poly = np.vstack([V, V[:1]])
    ax[0].plot(poly[:, 0], poly[:, 1], color='gray', lw=1)
    for j, (x, y) in enumerate(V):
        ax[0].annotate(f'A{j}', (x, y), xytext=(x * 1.12, y * 1.12), ha='center', va='center', fontsize=12, weight='bold')
    ax[0].set_aspect('equal'); ax[0].axis('off'); ax[0].legend(markerscale=4, loc='lower right')
    ax[0].set_title('Players as convex mixtures of archetypes')
    im = ax[1].imshow(prof[cols].to_numpy(), cmap='RdBu_r', vmin=0, vmax=1, aspect='auto')
    ax[1].set_xticks(range(len(cols)), cols, rotation=60, ha='right')
    ax[1].set_yticks(range(k), [f'A{j} (n={n})' for j, n in enumerate(prof['n_dominant'])])
    for i in range(k):
        for j, c in enumerate(cols):
            ax[1].text(j, i, f"{prof.iloc[i][c]:.2f}", ha='center', va='center', fontsize=7)
    fig.colorbar(im, ax=ax[1], shrink=0.8, label='percentile')
    ax[1].set_title('Archetype profiles (decoded simplex vertices)')
    fig.suptitle(f'DeepAA archetypes: {tag}')
    fig.tight_layout()
    fig.savefig(FIG / f'archetypes_{tag}.png', dpi=150, bbox_inches='tight')
    plt.close(fig)


def run(group, version, n_boot, n_jobs):
    """한 묶음의 평가, k 선택, 최종 모델 저장, 결과 표와 그림 출력을 차례로 한다."""
    tag = f'{group}_{version}'
    df, X = load(group, version)
    cols = feature_cols(group, version)
    print(f'{tag}: {len(df)}행 (KBO {(df.league == "KBO").sum()}, MLB {(df.league == "MLB").sum()}), 피처 {len(cols)}개', flush=True)
    res, mains = evaluate(df, X, n_boot, n_jobs)
    k_pick = choose(res)
    res['selected'] = res['k'] == k_pick
    res.round(4).to_csv(TAB / f'selection_{tag}.csv', index=False)
    plot_selection(res, k_pick, tag)
    print(res.round(3).to_string(index=False), flush=True)

    # 규칙을 통과한 k가 없으면 두 안정성 중 작은 값이 가장 큰 k를 참고용으로 분석한다(결과 문서에 따로 표시).
    k_use = k_pick if k_pick else int(res.loc[res[['boot_ARI', 'season_ARI']].min(axis=1).idxmax(), 'k'])
    m = mains[k_use]
    # 원형 번호는 최대 가중치로 묶은 선수 수가 많은 순서로 다시 매긴다.
    order = np.argsort(-np.bincount(m['weights'].argmax(1), minlength=k_use))
    W, Zp = m['weights'][:, order], m['profiles'][order]
    lab = W.argmax(1)

    prof = pd.DataFrame(to_pct(Zp), columns=cols)
    prof['n_dominant'] = np.bincount(lab, minlength=k_use)
    prof['mean_weight'] = W.mean(0)
    prof['KBO_share'] = [(df.loc[lab == j, 'league'] == 'KBO').mean() for j in range(k_use)]
    prof['description'] = [describe(r, cols) for _, r in prof.iterrows()]
    prof.insert(0, 'archetype', range(k_use))
    prof.round(3).to_csv(TAB / f'profile_{tag}.csv', index=False, encoding='utf-8-sig')

    size_col = 'PA' if group == 'hitter' else 'TBF'
    out = df[['league', 'season', 'player_id', 'name', 'team', size_col]].copy()
    out['archetype'] = lab
    out['max_weight'] = W.max(1)
    for j in range(k_use):
        out[f'w_{j}'] = W[:, j].round(4)
    out.to_csv(DATA_OUT / f'deepaa_{tag}.csv', index=False, encoding='utf-8-sig')

    outcomes(df, W, group).to_csv(TAB / f'outcomes_{tag}.csv', index=False)
    examples(df, W, size_col).to_csv(TAB / f'examples_{tag}.csv', index=False, encoding='utf-8-sig')
    pers = persistence(df, W)
    plot_types(df, W, prof, cols, tag)

    model = D.DeepAA(X.shape[1], k_use)
    model.load_state_dict(m['state'])
    torch.save({'state_dict': model.state_dict(), 'k': k_use, 'archetype_order': order.tolist(),
                'features': [c + '_pct' for c in cols], 'input_transform': '(pct - 0.5) * sqrt(12)',
                'hyperparameters': dict(zip(['hidden', 'beta', 'lambda_at', 'lr', 'weight_decay', 'max_epochs',
                                             'patience'], hp_key()))}, MOD / f'deepaa_{tag}.pt')
    r = res.set_index('k').loc[k_use]
    return {'group': group, 'version': version, 'n': len(df), 'n_KBO': int((df.league == 'KBO').sum()),
            'features': len(cols), 'k_selected': k_pick or f'없음(참고 k={k_use})', 'val_R2': r['val_R2'],
            'linearAA_val_R2': r['linearAA_val_R2'], 'PCA_val_R2': r['PCA_val_R2'], 'gap': r['gap'],
            'boot_ARI': r['boot_ARI'], 'season_ARI': r['season_ARI'], 'max_weight_median': r['max_weight_median'],
            **{k: v for k, v in pers.items()}}


def main():
    """명령행 인자로 고른 묶음을 차례로 실행하고 요약 표를 저장한다."""
    ap = argparse.ArgumentParser()
    ap.add_argument('--group', choices=['hitter', 'pitcher'], nargs='*', default=['hitter', 'pitcher'])
    ap.add_argument('--version', choices=['S', 'F'], nargs='*', default=['S', 'F'])
    ap.add_argument('--n-boot', type=int, default=50)
    ap.add_argument('--n-jobs', type=int, default=os.cpu_count())
    args = ap.parse_args()
    for d in (TAB, FIG, MOD, DATA_OUT):
        d.mkdir(parents=True, exist_ok=True)
    rows = [run(g, v, args.n_boot, args.n_jobs) for g in args.group for v in args.version]
    summary = pd.DataFrame(rows)
    path = TAB / 'summary.csv'
    if path.exists():
        old = pd.read_csv(path)
        keep = ~old.set_index(['group', 'version']).index.isin(summary.set_index(['group', 'version']).index)
        summary = pd.concat([old[keep], summary])
    summary.round(4).to_csv(path, index=False, encoding='utf-8-sig')
    print(summary.round(3).to_string(index=False))


if __name__ == '__main__':
    main()

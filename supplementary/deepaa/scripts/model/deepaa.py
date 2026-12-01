"""Deep Archetypal Analysis(DeepAA) 모델과 학습 함수.

Keller et al. (2019), "Deep Archetypal Analysis", arXiv:1901.10799의 구조를 따른다.
선수-시즌 백분위 벡터를 VAE로 압축하되, 잠재 평균이 k개 원형(심플렉스 꼭짓점)의 볼록 결합이 되도록
원형 손실(AT-loss)을 더한다. 각 선수는 원형 가중치 a(합 1, 음수 없음)로 표현되고,
가장 큰 가중치의 원형을 그 선수의 유형으로 본다.

실험 실행은 같은 폴더의 run_deepaa.py가 맡는다.
"""
import numpy as np
import torch
from torch import nn

# 하이퍼파라미터. 타자 S 묶음, 원형 4개에서 검증 복원 R²로 고른 값이며 모든 실행에 같게 쓴다(results/deepaa/README.md).
HIDDEN = 64
BETA = 0.05         # KL 항 가중치
LAMBDA_AT = 3.0     # 원형 손실 가중치
LR = 3e-3
WEIGHT_DECAY = 1e-5
MAX_EPOCHS = 4000
PATIENCE = 300


def simplex_vertices(k):
    """원점을 중심으로 하는 (k-1)차원 정규 심플렉스의 꼭짓점 k개. 꼭짓점의 노름은 1이다."""
    E = np.eye(k) - 1.0 / k
    _, _, vt = np.linalg.svd(E)
    V = E @ vt[: k - 1].T
    return V / np.linalg.norm(V, axis=1, keepdims=True)


class DeepAA(nn.Module):
    """인코더는 은닉층 두 개를 거쳐 원형 가중치 a, 원형 구성 가중치 b, 잠재 평균 mu, 로그 분산을 내고,
    디코더는 잠재 좌표에서 입력을 복원한다(논문 그림 2)."""

    def __init__(self, p, k, hidden=HIDDEN):
        super().__init__()
        self.k = k
        self.enc = nn.Sequential(nn.Linear(p, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU())
        self.head_a = nn.Linear(hidden, k)
        self.head_b = nn.Linear(hidden, k)
        self.head_mu = nn.Linear(hidden, k - 1)
        self.head_lv = nn.Linear(hidden, k - 1)
        self.dec = nn.Sequential(nn.Linear(k - 1, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(),
                                 nn.Linear(hidden, p))
        self.register_buffer('Z', torch.tensor(simplex_vertices(k), dtype=torch.float32))

    def forward(self, x):
        h = self.enc(x)
        return torch.softmax(self.head_a(h), 1), self.head_b(h), self.head_mu(h), self.head_lv(h)

    def losses(self, x, sample=True):
        a, b_logit, mu, lv = self(x)
        # 원형 손실: 잠재 평균은 꼭짓점의 볼록 결합(a·Z)에 가깝고, 잠재 평균의 볼록 결합(B·mu)은 꼭짓점에 가까워야 한다.
        B = torch.softmax(b_logit, 0).T
        at = ((mu - a @ self.Z) ** 2).sum(1).mean() + ((self.Z - B @ mu) ** 2).sum()
        t = mu + torch.exp(0.5 * lv) * torch.randn_like(mu) if sample else mu
        rec = ((x - self.dec(t)) ** 2).sum(1).mean()
        kl = 0.5 * (mu ** 2 + lv.exp() - lv - 1).sum(1).mean()
        return rec, kl, at

    @torch.no_grad()
    def weights(self, x):
        return self(x)[0]

    @torch.no_grad()
    def reconstruct(self, x):
        """원형 가중치만으로 복원한 값. 잠재 좌표를 a·Z로 두고 디코딩한다."""
        return self.dec(self.weights(x) @ self.Z)

    @torch.no_grad()
    def archetypes(self):
        """꼭짓점을 디코딩한 원형의 입력 공간 좌표(k × p)."""
        return self.dec(self.Z)


def _t(X):
    return torch.as_tensor(np.asarray(X), dtype=torch.float32)


def fit_deepaa(X_tr, X_va, k, seed):
    """전체 배치 Adam으로 학습하고 검증 손실로 조기 종료한다. 검증 손실이 가장 낮았던 시점의 모델을 돌려준다."""
    torch.manual_seed(seed)
    xt, xv = _t(X_tr), _t(X_va)
    model = DeepAA(xt.shape[1], k)
    opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    best, best_state, wait, epoch = np.inf, None, 0, 0
    for epoch in range(MAX_EPOCHS):
        model.train()
        rec, kl, at = model.losses(xt)
        opt.zero_grad()
        (rec + BETA * kl + LAMBDA_AT * at).backward()
        opt.step()
        model.eval()
        with torch.no_grad():
            rec, kl, at = model.losses(xv, sample=False)
            v = float(rec + BETA * kl + LAMBDA_AT * at)
        if v < best - 1e-5:
            best, wait = v, 0
            best_state = {n: p.detach().clone() for n, p in model.state_dict().items()}
        else:
            wait += 1
            if wait >= PATIENCE:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, {'val_loss': best, 'epochs': epoch + 1}


def r2(Y, Yh):
    Y, Yh = np.asarray(Y), np.asarray(Yh)
    return float(1 - ((Y - Yh) ** 2).sum() / ((Y - Y.mean(0)) ** 2).sum())


def fit_linear_aa(X, k, seed, steps=3000):
    """선형 원형 분석(Cutler & Breiman, 1994). X ≈ A·B·X에서 A, B를 행 소프트맥스로 두고 경사하강으로 푼다."""
    torch.manual_seed(seed)
    x = _t(X)
    A = torch.zeros(len(x), k).normal_(0, 0.01).requires_grad_()
    Bl = torch.zeros(k, len(x)).normal_(0, 0.01).requires_grad_()
    opt = torch.optim.Adam([A, Bl], lr=0.05)
    for _ in range(steps):
        Z = torch.softmax(Bl, 1) @ x
        loss = ((x - torch.softmax(A, 1) @ Z) ** 2).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return (torch.softmax(Bl, 1) @ x).detach()


def linear_aa_weights(Z, X, steps=1500):
    """원형 Z를 고정하고 새 데이터의 심플렉스 가중치를 푼다."""
    x = _t(X)
    A = torch.zeros(len(x), Z.shape[0]).requires_grad_()
    opt = torch.optim.Adam([A], lr=0.05)
    for _ in range(steps):
        loss = ((x - torch.softmax(A, 1) @ Z) ** 2).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return torch.softmax(A, 1).detach()

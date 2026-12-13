from __future__ import annotations

import time

import numpy as np
import torch
from torch import nn

from ..solvers.builder import N_FEATURES
from ..solvers.neural import NumpyMLP


BUCKET_WIDTHS = (8, 16, 32, 64, 128, 512)


def pad_groups(groups: list, labels: list) -> list:
    # Decisions are grouped by number of candidates so that padding stays small (keeps memory low)
    buckets = []
    lower = 0
    for width in BUCKET_WIDTHS:
        ids = [i for i, g in enumerate(groups) if lower < len(g) <= width]
        lower = width
        if not ids:
            continue
        w = max(len(groups[i]) for i in ids)
        x = np.zeros((len(ids), w, N_FEATURES), dtype=np.float32)
        mask = np.zeros((len(ids), w), dtype=bool)
        for row, i in enumerate(ids):
            x[row, : len(groups[i])] = groups[i]
            mask[row, : len(groups[i])] = True
        buckets.append((torch.from_numpy(x), torch.from_numpy(mask), torch.tensor([labels[i] for i in ids], dtype=torch.long)))
    return buckets


class PolicyNet(nn.Module):
    # Scores every candidate independently; a softmax over the candidates of one decision picks the next stop
    def __init__(self, hidden: tuple = (64, 64)):
        super().__init__()
        sizes = (N_FEATURES, *hidden)
        layers = []
        for a, b in zip(sizes[:-1], sizes[1:]):
            layers += [nn.Linear(a, b), nn.ReLU()]
        layers.append(nn.Linear(sizes[-1], 1))
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        scores = self.net(x).squeeze(-1)
        return scores.masked_fill(~mask, -1e9)


def batch_loss(model: PolicyNet, x, mask, y) -> torch.Tensor:
    return nn.functional.cross_entropy(model(x, mask), y)


def train_policy(train: tuple, val: tuple, hidden: tuple = (64, 64), epochs: int = 120, batch: int = 256,
                 lr: float = 2e-3, weight_decay: float = 1e-5, patience: int = 15, seed: int = 0) -> dict:
    torch.manual_seed(seed)
    model = PolicyNet(hidden)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    # Halve the learning rate when the validation loss stalls: big steps first, fine adjustments later
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.5, patience=4)
    total = sum(len(y) for _, _, y in train)
    history = {"train_loss": [], "val_loss": [], "val_top1": []}
    best_state, best_val, wait = None, float("inf"), 0
    started = time.perf_counter()
    for epoch in range(epochs):
        model.train()
        batches = []
        for k, (_, _, y) in enumerate(train):
            order = torch.randperm(len(y))
            batches += [(k, order[s:s + batch]) for s in range(0, len(y), batch)]
        running = 0.0
        for j in torch.randperm(len(batches)).tolist():
            k, idx = batches[j]
            x, mask, y = train[k]
            loss = batch_loss(model, x[idx], mask[idx], y[idx])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            running += loss.item() * len(idx)
        model.eval()
        val_loss = val_hits = val_total = 0.0
        with torch.no_grad():
            for vx, vm, vy in val:
                scores = model(vx, vm)
                val_loss += nn.functional.cross_entropy(scores, vy, reduction="sum").item()
                val_hits += (scores.argmax(dim=1) == vy).sum().item()
                val_total += len(vy)
        val_loss, val_top1 = val_loss / val_total, val_hits / val_total
        scheduler.step(val_loss)
        history["train_loss"].append(running / total)
        history["val_loss"].append(val_loss)
        history["val_top1"].append(val_top1)
        if val_loss < best_val - 1e-5:
            best_val, wait = val_loss, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            wait += 1
            if wait >= patience:
                break
    model.load_state_dict(best_state)
    return {
        "model": model,
        "history": history,
        "best_val_loss": best_val,
        "epochs_run": len(history["val_loss"]),
        "seconds": time.perf_counter() - started,
        "parameters": sum(p.numel() for p in model.parameters()),
    }


def export_numpy(model: PolicyNet) -> NumpyMLP:
    linears = [m for m in model.net if isinstance(m, nn.Linear)]
    weights = [m.weight.detach().numpy().T.astype(np.float64) for m in linears]
    biases = [m.bias.detach().numpy().astype(np.float64) for m in linears]
    return NumpyMLP(weights, biases)


def ranking_metrics(score_fn, groups: list, labels: list) -> dict:
    top1 = top3 = rr = count = 0
    for feats, label in zip(groups, labels):
        if len(feats) < 2:
            continue
        scores = np.asarray(score_fn(feats))
        rank = int((scores > scores[label]).sum()) + 1
        top1 += rank == 1
        top3 += rank <= 3
        rr += 1.0 / rank
        count += 1
    return {"top1": top1 / count, "top3": top3 / count, "mrr": rr / count, "decisions": count}

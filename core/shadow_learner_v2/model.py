import numpy as np

class ShadowModel:
    def __init__(self, n_features=3, lr=0.001, l2=0.001):
        self.lr = lr
        self.l2 = l2
        self.mean = None
        self.scale = None
        self.w_reg = np.zeros(n_features + 1)
        self.w_cls = np.zeros((n_features + 1, 3))

    def transform(self, X, fit=False):
        X = np.asarray(X, dtype=np.float64)
        if fit:
            self.mean = X.mean(axis=0)
            self.scale = X.std(axis=0)
            self.scale[self.scale < 1e-12] = 1.0
        return (X - self.mean) / self.scale

    def design(self, X):
        return np.column_stack([np.ones(len(X)), X])

    def huber_gradient(self, error, delta=3.0):
        return np.clip(error, -delta, delta)

    def train_batch(self, X, y, epochs=10):
        X = self.transform(X, fit=self.mean is None)
        A = self.design(X)
        y = np.asarray(y, dtype=np.float64)

        classes = np.where(y > 3, 0, np.where(y < -3, 2, 1))

        for _ in range(epochs):
            error = A @ self.w_reg - y
            grad = A.T @ self.huber_gradient(error) / len(y)
            grad[1:] += self.l2 * self.w_reg[1:]
            self.w_reg -= self.lr * grad

            logits = A @ self.w_cls
            logits -= logits.max(axis=1, keepdims=True)
            probs = np.exp(logits)
            probs /= probs.sum(axis=1, keepdims=True)

            target = np.eye(3)[classes]
            grad_cls = A.T @ (probs - target) / len(y)
            grad_cls[1:] += self.l2 * self.w_cls[1:]
            self.w_cls -= self.lr * grad_cls

    def predict(self, X):
        A = self.design(self.transform(X))
        regression = A @ self.w_reg
        logits = A @ self.w_cls
        logits -= logits.max(axis=1, keepdims=True)
        probs = np.exp(logits)
        probs /= probs.sum(axis=1, keepdims=True)
        return regression, probs

    def save(self, path):
        np.savez(
            path,
            mean=self.mean,
            scale=self.scale,
            w_reg=self.w_reg,
            w_cls=self.w_cls
        )

    def load(self, path):
        data = np.load(path)
        self.mean = data["mean"]
        self.scale = data["scale"]
        self.w_reg = data["w_reg"]
        self.w_cls = data["w_cls"]

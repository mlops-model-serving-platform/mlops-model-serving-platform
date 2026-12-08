"""Entraîne un modèle Iris et le sauvegarde avec joblib."""
import os

import joblib
from sklearn.datasets import load_iris
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split


def train(output_path: str | None = None) -> float:
    """Entraîne, sauvegarde le modèle, retourne l'accuracy sur le jeu de test."""
    iris = load_iris()
    X_train, X_test, y_train, y_test = train_test_split(
        iris.data, iris.target, test_size=0.2, random_state=42, stratify=iris.target
    )
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    accuracy = float(model.score(X_test, y_test))

    output_path = output_path or os.getenv("MODEL_PATH", "model/model.pkl")
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    # On sauvegarde aussi les noms de classes pour renvoyer "setosa", etc.
    joblib.dump({"model": model, "target_names": list(iris.target_names)}, output_path)
    return accuracy


if __name__ == "__main__":
    acc = train()
    print(f"Model saved. Test accuracy: {acc:.3f}")
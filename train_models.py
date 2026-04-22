"""
Xây dựng và đánh giá 3 mô hình: RNN, LSTM, biLSTM
Nhiệm vụ: Dự đoán hành vi tiếp theo của người dùng (8 lớp)
Chạy: python train_models.py
"""
import os, warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
warnings.filterwarnings('ignore')

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (classification_report, confusion_matrix,
                             accuracy_score, f1_score, precision_score, recall_score)

import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import (Embedding, SimpleRNN, LSTM, Bidirectional,
                                      Dense, Dropout, GlobalAveragePooling1D)
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint
from tensorflow.keras.utils import to_categorical

from config import (DATA_PATH, MODEL_DIR, PLOTS_DIR,
                    ACTIONS, N_ACTIONS, ACTION_TO_IDX, IDX_TO_ACTION, SEQ_LEN)

# ──────────────────────────────────────────────
# 1. LOAD & TIỀN XỬ LÝ
# ──────────────────────────────────────────────
def load_and_preprocess():
    df = pd.read_csv(DATA_PATH)
    df = df.sort_values(['user_id', 'timestamp']).reset_index(drop=True)
    df['action_idx'] = df['action'].map(ACTION_TO_IDX)

    X_seqs, y_labels = [], []
    for uid, group in df.groupby('user_id'):
        actions = group['action_idx'].tolist()
        if len(actions) <= SEQ_LEN:
            continue
        for i in range(len(actions) - SEQ_LEN):
            X_seqs.append(actions[i:i + SEQ_LEN])
            y_labels.append(actions[i + SEQ_LEN])

    X = np.array(X_seqs)          # (n, SEQ_LEN)
    y = to_categorical(y_labels, num_classes=N_ACTIONS)   # (n, 8)

    X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, random_state=42)
    X_val,   X_test, y_val,   y_test = train_test_split(X_temp, y_temp, test_size=0.50, random_state=42)

    print(f"[✓] Tập dữ liệu: Train={len(X_train)}, Val={len(X_val)}, Test={len(X_test)}")
    return X_train, X_val, X_test, y_train, y_val, y_test


# ──────────────────────────────────────────────
# 2. XÂY DỰNG CÁC MÔ HÌNH
# ──────────────────────────────────────────────
EMBED_DIM = 16
HIDDEN    = 64

def build_rnn():
    model = Sequential([
        Embedding(N_ACTIONS, EMBED_DIM, input_length=SEQ_LEN),
        SimpleRNN(HIDDEN, return_sequences=True),
        Dropout(0.3),
        SimpleRNN(32),
        Dropout(0.3),
        Dense(N_ACTIONS, activation='softmax'),
    ], name='RNN')
    model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
    return model

def build_lstm():
    model = Sequential([
        Embedding(N_ACTIONS, EMBED_DIM, input_length=SEQ_LEN),
        LSTM(HIDDEN, return_sequences=True),
        Dropout(0.3),
        LSTM(32),
        Dropout(0.3),
        Dense(N_ACTIONS, activation='softmax'),
    ], name='LSTM')
    model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
    return model

def build_bilstm():
    model = Sequential([
        Embedding(N_ACTIONS, EMBED_DIM, input_length=SEQ_LEN),
        Bidirectional(LSTM(HIDDEN, return_sequences=True)),
        Dropout(0.3),
        Bidirectional(LSTM(32)),
        Dropout(0.3),
        Dense(N_ACTIONS, activation='softmax'),
    ], name='biLSTM')
    model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])
    return model


# ──────────────────────────────────────────────
# 3. HUẤN LUYỆN
# ──────────────────────────────────────────────
def train_model(model, X_train, y_train, X_val, y_val, epochs=30):
    name = model.name
    ckpt_path = str(MODEL_DIR / f"{name.lower()}_best.h5")
    callbacks = [
        EarlyStopping(patience=5, restore_best_weights=True, verbose=0),
        ModelCheckpoint(ckpt_path, save_best_only=True, verbose=0),
    ]
    print(f"\n  Huấn luyện {name}...")
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=epochs,
        batch_size=64,
        callbacks=callbacks,
        verbose=0,
    )
    # Số epochs thực tế
    n_ep = len(history.history['loss'])
    best_val = max(history.history['val_accuracy'])
    print(f"  {name}: {n_ep} epochs, best val_acc = {best_val:.4f}")
    return history


# ──────────────────────────────────────────────
# 4. ĐÁNH GIÁ
# ──────────────────────────────────────────────
def evaluate_model(model, X_test, y_test, name):
    y_pred_prob = model.predict(X_test, verbose=0)
    y_pred = np.argmax(y_pred_prob, axis=1)
    y_true = np.argmax(y_test, axis=1)

    acc  = accuracy_score(y_true, y_pred)
    f1   = f1_score(y_true, y_pred, average='weighted', zero_division=0)
    prec = precision_score(y_true, y_pred, average='weighted', zero_division=0)
    rec  = recall_score(y_true, y_pred, average='weighted', zero_division=0)

    print(f"\n  [{name}] Accuracy={acc:.4f}  F1={f1:.4f}  Precision={prec:.4f}  Recall={rec:.4f}")
    print(classification_report(y_true, y_pred, target_names=ACTIONS, zero_division=0))
    return {'name': name, 'accuracy': acc, 'f1': f1, 'precision': prec, 'recall': rec,
            'y_true': y_true, 'y_pred': y_pred}


# ──────────────────────────────────────────────
# 5. VISUALISATION
# ──────────────────────────────────────────────
def plot_training_curves(histories, names):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    colors = ['#e74c3c', '#3498db', '#2ecc71']

    for hist, name, color in zip(histories, names, colors):
        axes[0].plot(hist.history['loss'],     color=color, lw=2, label=f'{name} Train')
        axes[0].plot(hist.history['val_loss'], color=color, lw=2, linestyle='--', label=f'{name} Val')
        axes[1].plot(hist.history['accuracy'],     color=color, lw=2, label=f'{name} Train')
        axes[1].plot(hist.history['val_accuracy'], color=color, lw=2, linestyle='--', label=f'{name} Val')

    for ax, title, ylabel in zip(axes, ['Loss theo Epoch', 'Accuracy theo Epoch'], ['Loss', 'Accuracy']):
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.set_xlabel('Epoch'); ax.set_ylabel(ylabel)
        ax.legend(loc='best', fontsize=8); ax.grid(alpha=0.3)

    plt.suptitle('So sánh quá trình huấn luyện: RNN vs LSTM vs biLSTM', fontsize=15, fontweight='bold')
    plt.tight_layout()
    out = str(PLOTS_DIR / 'training_curves.png')
    plt.savefig(out, dpi=150, bbox_inches='tight'); plt.close()
    print(f"[✓] Lưu biểu đồ → {out}")


def plot_confusion_matrices(results):
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    for res, ax in zip(results, axes):
        cm = confusion_matrix(res['y_true'], res['y_pred'])
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax,
                    xticklabels=ACTIONS, yticklabels=ACTIONS)
        ax.set_title(f"{res['name']}\nAcc={res['accuracy']:.3f}", fontsize=12, fontweight='bold')
        ax.set_xlabel('Dự đoán'); ax.set_ylabel('Thực tế')
        ax.tick_params(axis='x', rotation=45, labelsize=8)
        ax.tick_params(axis='y', rotation=0,  labelsize=8)

    plt.suptitle('Ma trận nhầm lẫn — RNN vs LSTM vs biLSTM', fontsize=14, fontweight='bold')
    plt.tight_layout()
    out = str(PLOTS_DIR / 'confusion_matrices.png')
    plt.savefig(out, dpi=150, bbox_inches='tight'); plt.close()
    print(f"[✓] Lưu biểu đồ → {out}")


def plot_metrics_comparison(results):
    metrics = ['accuracy', 'f1', 'precision', 'recall']
    labels  = ['Accuracy', 'F1-Score', 'Precision', 'Recall']
    names   = [r['name'] for r in results]
    colors  = ['#e74c3c', '#3498db', '#2ecc71']
    x       = np.arange(len(metrics))
    width   = 0.25

    fig, ax = plt.subplots(figsize=(10, 6))
    for i, (res, color) in enumerate(zip(results, colors)):
        vals = [res[m] for m in metrics]
        bars = ax.bar(x + i * width, vals, width, label=res['name'],
                      color=color, alpha=0.85, edgecolor='white')
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.005,
                    f'{val:.3f}', ha='center', va='bottom', fontsize=9, fontweight='bold')

    ax.set_xlabel('Metric', fontsize=12); ax.set_ylabel('Score', fontsize=12)
    ax.set_title('So sánh hiệu suất: RNN vs LSTM vs biLSTM', fontsize=14, fontweight='bold')
    ax.set_xticks(x + width); ax.set_xticklabels(labels, fontsize=11)
    ax.set_ylim(0, 1.1); ax.legend(fontsize=11); ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    out = str(PLOTS_DIR / 'metrics_comparison.png')
    plt.savefig(out, dpi=150, bbox_inches='tight'); plt.close()
    print(f"[✓] Lưu biểu đồ → {out}")


# ──────────────────────────────────────────────
# 6. CHỌN MÔ HÌNH TỐT NHẤT
# ──────────────────────────────────────────────
def select_best_model(models, results):
    best_idx = max(range(len(results)), key=lambda i: results[i]['f1'])
    best_res = results[best_idx]
    best_mod = models[best_idx]

    print("\n" + "=" * 60)
    print("  ĐÁNH GIÁ VÀ LỰA CHỌN MÔ HÌNH TỐT NHẤT")
    print("=" * 60)
    for r in results:
        flag = " ← BEST" if r['name'] == best_res['name'] else ""
        print(f"  {r['name']:8s}  Acc={r['accuracy']:.4f}  F1={r['f1']:.4f}  "
              f"Prec={r['precision']:.4f}  Rec={r['recall']:.4f}{flag}")

    print(f"\n  Mô hình được chọn: {best_res['name']}")
    print("  Lý do:")
    if best_res['name'] == 'biLSTM':
        print("  → biLSTM xử lý chuỗi theo cả hai chiều (forward & backward),")
        print("    giúp nắm bắt ngữ cảnh toàn diện hơn RNN và LSTM đơn hướng.")
        print("    Điều này đặc biệt có lợi khi hành vi người dùng phụ thuộc")
        print("    vào cả lịch sử trước và xu hướng tương lai trong chuỗi.")
    elif best_res['name'] == 'LSTM':
        print("  → LSTM vượt trội nhờ cơ chế cổng (forget, input, output gates)")
        print("    giúp ghi nhớ phụ thuộc dài hạn hiệu quả hơn SimpleRNN,")
        print("    đồng thời tránh được vấn đề vanishing gradient.")
    else:
        print("  → RNN đạt hiệu suất tốt nhất cho dữ liệu này, có thể do")
        print("    chuỗi ngắn (SEQ_LEN=10) không đòi hỏi bộ nhớ dài hạn,")
        print("    và RNN tổng quát hoá tốt hơn với tập dữ liệu này.")

    # Lưu model_best
    best_path = str(MODEL_DIR / 'model_best.h5')
    best_mod.save(best_path)
    print(f"\n[✓] Đã lưu model_best → {best_path}")
    return best_mod, best_res


# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────
if __name__ == '__main__':
    print("=" * 60)
    print("  XÂY DỰNG MÔ HÌNH RNN / LSTM / biLSTM")
    print("=" * 60)

    X_train, X_val, X_test, y_train, y_val, y_test = load_and_preprocess()

    models_builders = [('RNN', build_rnn), ('LSTM', build_lstm), ('biLSTM', build_bilstm)]
    models, histories, results = [], [], []

    for name, builder in models_builders:
        model = builder()
        hist  = train_model(model, X_train, y_train, X_val, y_val)
        res   = evaluate_model(model, X_test, y_test, name)
        models.append(model); histories.append(hist); results.append(res)

    print("\n[✓] Vẽ biểu đồ so sánh...")
    plot_training_curves(histories, [r['name'] for r in results])
    plot_confusion_matrices(results)
    plot_metrics_comparison(results)

    best_model, best_result = select_best_model(models, results)
    print("\n[✓] Huấn luyện hoàn tất! Xem biểu đồ trong thư mục plots/")

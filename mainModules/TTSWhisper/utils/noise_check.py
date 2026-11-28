import sounddevice as sd
import numpy as np

sample_rate = 16000
chunk_size = int(sample_rate * 0.2)

print("1. Помолчите 5 секунд (измеряем фоновый шум)...")
noise_levels = []
with sd.InputStream(samplerate=sample_rate, channels=1, dtype='float32') as stream:
    for _ in range(25):  # 25 чанков по 0.2 сек = 5 сек
        chunk, _ = stream.read(chunk_size)
        vol = float(np.linalg.norm(chunk) / np.sqrt(len(chunk)))
        noise_levels.append(vol)

    print("2. Теперь поговорите 5 секунд обычным голосом...")
    speech_levels = []
    for _ in range(25):
        chunk, _ = stream.read(chunk_size)
        vol = float(np.linalg.norm(chunk) / np.sqrt(len(chunk)))
        speech_levels.append(vol)

max_noise = max(noise_levels)
avg_speech = np.mean(speech_levels)
recommended_threshold = round(max_noise * 1.8, 4)

print(f"\nМаксимальный шум в тишине: {max_noise:.4f}")
print(f"Средняя громкость речи:    {avg_speech:.4f}")
print(f"Рекомендуемый порог:       {recommended_threshold}")

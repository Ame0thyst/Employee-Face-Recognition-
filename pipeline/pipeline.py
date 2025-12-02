# pipeline/pipeline.py

# ============ Imports ============ 
import os, time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import json
import tensorflow as tf
from tensorflow.keras.callbacks import Callback, EarlyStopping
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Conv2D, MaxPooling2D, Flatten, Dense, Dropout
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.regularizers import l2

# ============ Fungsi utama ============ 
def new_data():
    # Path data
    train_dir = r"model/Face Images/Final Training Images"
    test_dir  = r"model/Face Images/Final Testing Images"

    # Pastikan direktori model ada
    os.makedirs("model", exist_ok=True)

    # Data generator (bisa ditambah augmentasi jika perlu)
    train_datagen = ImageDataGenerator(rescale=1./255)
    test_datagen  = ImageDataGenerator(rescale=1./255)

    train_generator = train_datagen.flow_from_directory(
        train_dir,
        target_size=(150, 150),
        batch_size=32,
        class_mode='categorical'
    )

    test_generator = test_datagen.flow_from_directory(
        test_dir,
        target_size=(150, 150),
        batch_size=32,
        class_mode='categorical'
    )

    # Callback: berhenti jika val_accuracy >= 96%
    class CustomEarlyStopping(Callback):
        def on_epoch_end(self, epoch, logs=None):
            logs = logs or {}
            val_acc = logs.get('val_accuracy')
            if val_acc is not None and val_acc >= 0.96:
                print(f"\nAkurasi validasi {val_acc*100:.2f}%, menghentikan pelatihan.")
                self.model.stop_training = True

    # Model CNN sederhana
    model = Sequential([
        Conv2D(32, (3, 3), activation='relu', input_shape=(150, 150, 3)),
        MaxPooling2D((2, 2)),
        Conv2D(64, (3, 3), activation='relu'),
        MaxPooling2D((2, 2)),
        Conv2D(128, (3, 3), activation='relu', kernel_regularizer=l2(0.001)),
        MaxPooling2D((2, 2)),
        Flatten(),
        Dense(512, activation='relu'),
        Dropout(0.3),
        Dense(train_generator.num_classes, activation='softmax')
    ])

    model.compile(
        loss='categorical_crossentropy',
        optimizer=Adam(),
        metrics=['accuracy']
    )

    call = CustomEarlyStopping()

    # Hindari 0 division jika sampel sedikit
    steps_per_epoch      = max(1, train_generator.samples // train_generator.batch_size)
    validation_steps     = max(1, test_generator.samples  // test_generator.batch_size)

    start = time.time()
    history = model.fit(
        train_generator,
        steps_per_epoch=steps_per_epoch,
        validation_data=test_generator,
        validation_steps=validation_steps,
        epochs=20,
        callbacks=[call]
    )
    dur = time.time() - start
    print('Total Training Time:', round(dur/60), 'minutes')

    with open("model/class_indices.json", "w") as f:
        json.dump(train_generator.class_indices, f)

    # Simpan model
    model.save('model/Model_Face_Recognition.h5')

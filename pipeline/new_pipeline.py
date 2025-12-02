import os, time, json, math
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau, ModelCheckpoint
from tensorflow.keras.layers import Dense, Dropout, BatchNormalization
from tensorflow.keras.models import Model
from tensorflow.keras.applications import MobileNetV2
import cv2


def _crop_face(img, img_size):
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(60, 60))
    if len(faces) > 0:
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        face = img[y:y + h, x:x + w]
    else:
        face = img
    face = cv2.resize(face, (img_size, img_size))
    return face


def new_data_mobilenet(img_size=224, batch_size=32):
    train_dir = r"model/Face Images/Final Training Images"
    test_dir = r"model/Face Images/Final Testing Images"
    model_dir = r"model"
    os.makedirs(model_dir, exist_ok=True)

    def preprocess(img):
        return _crop_face(img, img_size)

    train_datagen = ImageDataGenerator(
        preprocessing_function=preprocess,
        rescale=1.0 / 255,
        rotation_range=20,
        width_shift_range=0.1,
        height_shift_range=0.1,
        zoom_range=0.15,
        brightness_range=(0.8, 1.2),
        horizontal_flip=True,
    )
    test_datagen = ImageDataGenerator(preprocessing_function=preprocess, rescale=1.0 / 255)

    train_gen = train_datagen.flow_from_directory(
        train_dir, target_size=(img_size, img_size), batch_size=batch_size, class_mode="categorical", shuffle=True
    )
    test_gen = test_datagen.flow_from_directory(
        test_dir, target_size=(img_size, img_size), batch_size=batch_size, class_mode="categorical", shuffle=False
    )

    with open(os.path.join(model_dir, "class_indices.json"), "w") as f:
        json.dump(train_gen.class_indices, f)

    counts = np.bincount(train_gen.classes)
    num_classes = len(counts)
    total = counts.sum()
    class_weight = {i: (total / (num_classes * counts[i])) if counts[i] > 0 else 0.0 for i in range(num_classes)}

    steps_per_epoch = max(1, train_gen.samples // batch_size)
    validation_steps = max(1, test_gen.samples // batch_size)

    base = MobileNetV2(include_top=False, weights="imagenet", input_shape=(img_size, img_size, 3), pooling="avg")
    x = base.output
    x = Dropout(0.4)(x)
    x = Dense(256, activation="relu")(x)
    x = BatchNormalization()(x)
    x = Dropout(0.3)(x)
    out = Dense(train_gen.num_classes, activation="softmax")(x)
    model = Model(inputs=base.input, outputs=out)

    for layer in base.layers:
        layer.trainable = False

    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3), loss="categorical_crossentropy", metrics=["accuracy"])

    callbacks = [
        EarlyStopping(monitor="val_loss", patience=5, restore_best_weights=True),
        ReduceLROnPlateau(monitor="val_loss", factor=0.5, patience=2),
        ModelCheckpoint(os.path.join(model_dir, "Model_Face_Recognition.h5"), monitor="val_accuracy", save_best_only=True),
    ]

    model.fit(
        train_gen,
        steps_per_epoch=steps_per_epoch,
        validation_data=test_gen,
        validation_steps=validation_steps,
        epochs=25,
        class_weight=class_weight,
        callbacks=callbacks,
    )

    for layer in base.layers[-40:]:
        layer.trainable = True

    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4), loss="categorical_crossentropy", metrics=["accuracy"])

    model.fit(
        train_gen,
        steps_per_epoch=steps_per_epoch,
        validation_data=test_gen,
        validation_steps=validation_steps,
        epochs=10,
        class_weight=class_weight,
        callbacks=callbacks,
    )

    model.save(os.path.join(model_dir, "Model_Face_Recognition.h5"), include_optimizer=False)

    test_gen.reset()
    preds = model.predict(test_gen, steps=math.ceil(test_gen.samples / batch_size))
    y_pred = np.argmax(preds, axis=1)
    y_true = test_gen.classes
    acc = float((y_pred == y_true).mean())
    return {"accuracy": acc, "samples": int(test_gen.samples), "classes": int(num_classes)}


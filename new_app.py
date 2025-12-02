from flask import Flask, render_template, Response, request
import cv2
from datetime import date, datetime
import os, json, time
import numpy as np
import tensorflow.keras.utils as image
from keras import models
from flask_mysqldb import MySQL
from pipeline.new_pipeline import new_data_mobilenet

capture = 0
result = None
last_confidence = None

try:
    os.mkdir('./static')
except OSError:
    pass

model = models.load_model('./model/Model_Face_Recognition.h5', compile=False)

index_to_label = None
try:
    with open('./model/class_indices.json', 'r') as f:
        class_indices = json.load(f)
        index_to_label = {v: k for k, v in class_indices.items()}
except Exception:
    index_to_label = None

app = Flask(__name__, template_folder='./templates')

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'pegawai'

mysql = MySQL(app)

camera = cv2.VideoCapture(0)
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def predict_face_from_bgr(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
    if len(faces) > 0:
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        face_roi = frame[y:y+h, x:x+w]
    else:
        face_roi = frame
    face_resized = cv2.resize(face_roi, (150, 150))
    arr = image.img_to_array(face_resized)
    arr = np.expand_dims(arr, axis=0)
    arr = arr / 255.0
    pred = model.predict(arr)
    vec = pred[0]
    idx = int(np.argmax(vec))
    prob = float(np.max(vec))
    if index_to_label and idx in index_to_label:
        label = index_to_label[idx]
        try:
            ident = int(label.replace('face', ''))
        except Exception:
            ident = idx + 1
    else:
        ident = idx + 1
    return ident, prob, idx

def gen_frames():
    global capture, result, last_confidence, data
    while True:
        ok, frame = camera.read()
        if ok:
            if capture:
                capture = 0
                p = os.path.sep.join(['static', data])
                cv2.imwrite(p, frame)
                ident, prob, idx = predict_face_from_bgr(frame)
                result = ident
                last_confidence = prob
            try:
                ret, buffer = cv2.imencode('.jpg', cv2.flip(frame,1))
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            except Exception:
                pass
        else:
            pass

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/requests', methods=['POST','GET'])
def tasks():
    global camera, data, result, last_confidence, capture
    if request.method == 'POST':
        if request.form.get('click') == 'Presensi':
            today = date.today()
            tanggal_presensi = today.strftime('%Y-%m-%d')
            now = datetime.now()
            waktu_presensi = now.strftime('%H:%M:%S')
            data = 'presensi_{}.jpg'.format(str(now).replace(':','.').replace(' ','_'))
            result = None
            capture = 1
            start = time.time()
            while capture == 1 and (time.time()-start) < 3.0:
                time.sleep(0.05)
            start2 = time.time()
            while result is None and (time.time()-start2) < 3.0:
                time.sleep(0.05)
            id_pegawai = result if result is not None else 0
            nama_pegawai = 'face' + str(id_pegawai)

            # Jika pengenalan gagal (id_pegawai=0 atau confidence rendah), jangan insert ke DB
            if id_pegawai == 0 or (last_confidence is not None and last_confidence < 0.5):
                return render_template('index.html')

            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO presensi(id_pegawai, tanggal_presensi, waktu_presensi, berhasil_presensi) VALUES(%s,%s,%s,%s) ''', (id_pegawai, tanggal_presensi, waktu_presensi, 1))
            mysql.connection.commit()
            cursor.close()
            pegawai = {
                'id_pegawai': id_pegawai,
                'nama_pegawai': nama_pegawai,
                'tanggal_presensi': tanggal_presensi,
                'waktu_presensi': waktu_presensi,
                'data': data,
                'confidence': round(float(last_confidence or 0.0), 4)
            }
            return render_template('presensi.html', **pegawai)

        if request.form.get('presensi-ulang') == 'Presensi Ulang':
            try:
                os.remove('./static/'+data)
            except Exception:
                pass
            data = ''
            return render_template('index.html')

        if request.form.get('new_data') == 'Pegawai Baru':
            return render_template('pegawai-baru.html')

        if request.form.get('halaman-presensi') == 'Halaman Presensi':
            return render_template('index.html')

        if request.form.get('submit_pegawai_baru') == 'Submit Pegawai Baru':
            next_id = len(os.listdir('./model/Face Images/Final Training Images/')) + 1
            train_folder = './model/Face Images/Final Training Images/' + 'face' + str(next_id)
            test_folder = './model/Face Images/Final Testing Images/' + 'face' + str(next_id)
            os.mkdir(train_folder)
            os.mkdir(test_folder)
            app.config['train_folder'] = train_folder
            app.config['test_folder'] = test_folder
            nama = request.form['nama']
            divisi = request.form['divisi']
            jabatan = request.form['jabatan']
            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO biodata(id_pegawai, nama_pegawai, divisi_pegawai, jabatan_pegawai) VALUES(%s,%s,%s,%s) ''', (next_id, nama, divisi, jabatan))
            mysql.connection.commit()
            cursor.close()
            files = request.files.getlist('file')
            for idx, file in enumerate(files):
                if idx < 5:
                    file.save(os.path.join(app.config['train_folder'], file.filename))
                else:
                    file.save(os.path.join(app.config['test_folder'], file.filename))
            try:
                new_data_mobilenet()
            except Exception:
                pass
            return render_template('sukses.html')

        if request.form.get('upload-presensi') == 'Unggah & Presensi':
            today = date.today()
            tanggal_presensi = today.strftime('%Y-%m-%d')
            now = datetime.now()
            waktu_presensi = now.strftime('%H:%M:%S')
            file = request.files.get('upload_file')
            if not file:
                return render_template('index.html')
            data = 'presensi_upload_{}.jpg'.format(str(now).replace(':','.').replace(' ','_'))
            file_bytes = np.frombuffer(file.read(), np.uint8)
            frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            if frame is None:
                return render_template('index.html')
            cv2.imwrite(os.path.sep.join(['static', data]), frame)
            id_pegawai, conf, _ = predict_face_from_bgr(frame)
            nama_pegawai = 'face' + str(id_pegawai)

            # Jika confidence rendah atau id tidak valid, jangan insert
            if id_pegawai == 0 or (conf is not None and conf < 0.5):
                return render_template('index.html')

            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO presensi(id_pegawai, tanggal_presensi, waktu_presensi, berhasil_presensi) VALUES(%s,%s,%s,%s) ''', (id_pegawai, tanggal_presensi, waktu_presensi, 1))
            mysql.connection.commit()
            cursor.close()
            pegawai = {
                'id_pegawai': id_pegawai,
                'nama_pegawai': nama_pegawai,
                'tanggal_presensi': tanggal_presensi,
                'waktu_presensi': waktu_presensi,
                'data': data,
                'confidence': round(float(conf or 0.0), 4)
            }
            return render_template('presensi.html', **pegawai)

    elif request.method == 'GET':
        return render_template('index.html')

    return render_template('index.html')

if __name__ == '__main__':
    app.run()
    camera.release()
    cv2.destroyAllWindows()

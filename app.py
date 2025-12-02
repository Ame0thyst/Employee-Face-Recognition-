from flask import Flask, render_template, Response, request
import cv2
from datetime import date, datetime
import os, sys, json
import numpy as np
from threading import Thread
import fnmatch, time
import tensorflow
import tensorflow.keras.utils as image
from tensorflow import keras
from keras import models
from flask_mysqldb import MySQL
from pipeline.pipeline import new_data

global rec_frame, out, capture, upload_folder, allowed_extensions
capture=0
result = None
last_confidence = None

# Membuat direktori untuk menyimpan foto hasil presensi
try:
    os.mkdir('./static')
except OSError as error:
    pass

# Muat model
model = models.load_model('./model/Model_Face_Recognition.h5', compile=False)

index_to_label = None
try:
    with open('./model/class_indices.json', 'r') as f:
        class_indices = json.load(f)
        index_to_label = {v: k for k, v in class_indices.items()}
except Exception:
    index_to_label = None

# Inisiasi aplikasi Flask
app = Flask(__name__, template_folder='./templates')

# Koneksi ke basis data
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'pegawai'
 
mysql = MySQL(app)

camera = cv2.VideoCapture(0)

face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def predict_face_from_bgr(frame):
    global index_to_label
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
    if len(faces) > 0:
        x, y, w, h = max(faces, key=lambda b: b[2] * b[3])
        face_roi = frame[y:y+h, x:x+w]
    else:
        face_roi = frame

    face_resized = cv2.resize(face_roi, (150, 150))
    test_image = image.img_to_array(face_resized)
    test_image = np.expand_dims(test_image, axis=0)
    test_image = test_image / 255.0

    prediction = model.predict(test_image)
    pred_vec = prediction[0]
    pred_idx = int(np.argmax(pred_vec))
    max_prob = float(np.max(pred_vec))

    if index_to_label and pred_idx in index_to_label:
        label = index_to_label[pred_idx]
        try:
            id_peg = int(label.replace('face', ''))
        except Exception:
            id_peg = pred_idx + 1
    else:
        id_peg = pred_idx + 1

    return id_peg, max_prob, pred_idx
 
# Membangkitkan kamera secara frame by frame
def gen_frames():
    global out, capture, rec_frame, result, data
    while True:
        success, frame = camera.read() 
        if success:
            if(capture):
                capture=0

                # Menyimpan foto ke direktori 'static'
                p = os.path.sep.join(['static', data])
                cv2.imwrite(p, frame)

                id_peg, max_prob, pred_idx = predict_face_from_bgr(frame)
                result = id_peg
                last_confidence = max_prob
                print(data)
                print({'pred_idx': pred_idx, 'id_pegawai': result, 'confidence': round(max_prob, 4)})

            try:
                ret, buffer = cv2.imencode('.jpg', cv2.flip(frame,1))
                frame = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            except Exception as e:
                pass
                
        else:
            pass

@app.route('/')
def index():
    return render_template('index.html')
    
@app.route('/video_feed')
def video_feed():
    return Response(gen_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/requests',methods=['POST','GET'])
def tasks():
    global switch,camera,data,check,id_pegawai,result,last_confidence
    if request.method == 'POST':
        if request.form.get('click') == 'Presensi':
            global capture
            today = date.today()
            tanggal_presensi = today.strftime("%Y-%m-%d")
            now = datetime.now()
            waktu_presensi = now.strftime("%H:%M:%S")

            # Membangkitkan data baru
            data = "presensi_{}.jpg".format(str(now).replace(":",'.').replace(" ",'_'))

            result = None
            capture=1

            start_wait = time.time()
            while capture == 1 and (time.time() - start_wait) < 3.0:
                time.sleep(0.05)

            start_wait2 = time.time()
            while result is None and (time.time() - start_wait2) < 3.0:
                time.sleep(0.05)

            id_pegawai = result if result is not None else 0
            nama_pegawai="face"+str(id_pegawai)

            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO presensi(id_pegawai, tanggal_presensi, waktu_presensi, berhasil_presensi) VALUES(%s,%s,%s,%s) ''',(id_pegawai,tanggal_presensi,waktu_presensi,1))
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
            # Menghapus foto di direktori 'static'
            os.remove('./static/'+data)
            data=''
            return render_template('index.html')

        if request.form.get('new_data') == 'Pegawai Baru':
            return render_template('pegawai-baru.html')

        if request.form.get('halaman-presensi') == 'Halaman Presensi':
            return render_template('index.html')

        if request.form.get('submit_pegawai_baru') == 'Submit Pegawai Baru':
            next = len(os.listdir('./model/Face Images/Final Training Images/'))+1
            train_folder = './model/Face Images/Final Training Images/'+'face'+str(next)
            test_folder = './model/Face Images/Final Testing Images/'+'face'+str(next)
            os.mkdir(train_folder)
            os.mkdir(test_folder)
            app.config['train_folder'] = train_folder
            app.config['test_folder'] = test_folder
            nama = request.form['nama']
            divisi = request.form['divisi']
            jabatan = request.form['jabatan']

            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO biodata(id_pegawai, nama_pegawai, divisi_pegawai, jabatan_pegawai) VALUES(%s,%s,%s,%s) ''',(next,nama,divisi,jabatan))
            mysql.connection.commit()
            cursor.close()

            files = request.files.getlist("file")
            for idx, file in enumerate(files):
                if idx < 5:
                    file.save(os.path.join(app.config['train_folder'], file.filename))
                else:
                    file.save(os.path.join(app.config['test_folder'], file.filename))
            new_data()
            return render_template('sukses.html')

        # Presensi melalui upload foto
        if request.form.get('upload-presensi') == 'Unggah & Presensi':
            today = date.today()
            tanggal_presensi = today.strftime("%Y-%m-%d")
            now = datetime.now()
            waktu_presensi = now.strftime("%H:%M:%S")

            file = request.files.get('upload_file')
            if not file:
                return render_template('index.html')

            data = "presensi_upload_{}.jpg".format(str(now).replace(":",'.').replace(" ",'_'))
            file_bytes = np.frombuffer(file.read(), np.uint8)
            frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
            if frame is None:
                return render_template('index.html')

            cv2.imwrite(os.path.sep.join(['static', data]), frame)

            id_pegawai, conf, pred_idx = predict_face_from_bgr(frame)
            nama_pegawai = "face" + str(id_pegawai)

            cursor = mysql.connection.cursor()
            cursor.execute(''' INSERT INTO presensi(id_pegawai, tanggal_presensi, waktu_presensi, berhasil_presensi) VALUES(%s,%s,%s,%s) ''',(id_pegawai,tanggal_presensi,waktu_presensi,1))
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
                          
    elif request.method=='GET':
        return render_template('index.html')

    return render_template('index.html')

if __name__ == '__main__':
    app.run()
    
camera.release()
cv2.destroyAllWindows()

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os
import uuid
from datetime import datetime
import json
import shutil
import asyncio

# Импортируем нашу систему распознавания
from face_recognition_module import face_system

# ========== СНАЧАЛА СОЗДАЕМ APP ==========
app = FastAPI(title="IoT Face Recognition System")

# ========== ПОТОМ ConnectionManager ==========
class ConnectionManager:
    def __init__(self):
        self.active_connections = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"✅ ESP32 подключен. Всего устройств: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"❌ ESP32 отключен. Осталось устройств: {len(self.active_connections)}")
    
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                self.disconnect(connection)

manager = ConnectionManager()

# ========== WebSocket endpoint ДОЛЖЕН БЫТЬ ПОСЛЕ создания manager ==========
@app.websocket("/ws/esp32")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Ждем сообщения от ESP32
            data = await websocket.receive_text()
            print(f"📨 От ESP32: {data}")
            
            # Отправляем подтверждение
            await websocket.send_text(f"Сервер получил: {data}")
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# ========== ДАЛЕЕ ИДЕТ ОСТАЛЬНОЙ КОД ==========
# Создаем папки при запуске
os.makedirs("uploads", exist_ok=True)
os.makedirs("students", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("debug_faces", exist_ok=True)
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)

# Загружаем/создаем базу данных
def load_database():
    try:
        with open("data/database.json", "r", encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"students": [], "recognitions": [], "stats": {"total_uploads": 0}}

def save_database(data):
    with open("data/database.json", "w") as f:
        json.dump(data, f, indent=2)

# Загружаем базу при старте
database = load_database()

# Главная страница - теперь минимальная
@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>IoT Face Recognition System</title>
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <link rel="stylesheet" href="/static/css/style.css">
    </head>
    <body>
        <div class="container">
            <!-- Header -->
            <div class="header">
                <h1><i class="fas fa-robot"></i> IoT Face Recognition System</h1>
                <p>Система распознавания лиц для IoT устройств на базе ESP32-CAM</p>
                
                <div class="status-badges">
                    <div class="badge badge-success server-status">
                        <i class="fas fa-circle"></i> Сервер активен
                    </div>
                    <div class="badge badge-warning">
                        <i class="fas fa-camera"></i> Готов к приему фото
                    </div>
                </div>
            </div>
            
            <!-- Tabs -->
            <div class="tabs">
                <div class="tab active" onclick="showTab('dashboard')">
                    <i class="fas fa-tachometer-alt"></i> Панель управления
                </div>
                <div class="tab" onclick="showTab('upload')">
                    <i class="fas fa-cloud-upload-alt"></i> Загрузка фото
                </div>
                <div class="tab" onclick="showTab('register')">
                    <i class="fas fa-user-plus"></i> Регистрация
                </div>
                <div class="tab" onclick="showTab('history')">
                    <i class="fas fa-history"></i> История
                </div>
                <div class="tab" onclick="showTab('stats')">
                    <i class="fas fa-chart-bar"></i> Статистика
                </div>
                <div class="tab" onclick="showTab('attendance')">
                    <i class="fas fa-clipboard-check"></i> Отметки
                </div>
                <div class="tab" onclick="showTab('esp32-control')">
                    <i class="fas fa-microchip"></i> ESP32 Control
                </div>
            </div>
            
            <!-- Dashboard Tab -->
            <div id="dashboard" class="tab-content active">
                <div class="dashboard-grid">
                    <!-- Quick Stats Card -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-chart-line"></i>
                                </div>
                                Быстрая статистика
                            </div>
                        </div>
                        <div class="stats-grid" id="quickStats">
                            <!-- Заполнится JavaScript -->
                        </div>
                        <button class="btn btn-outline" onclick="showTab('stats')" style="margin-top: 20px; width: 100%;">
                            <i class="fas fa-external-link-alt"></i> Подробная статистика
                        </button>
                    </div>
                    
                    <!-- Quick Actions Card -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-bolt"></i>
                                </div>
                                Быстрые действия
                            </div>
                        </div>
                        <div style="display: grid; gap: 15px;">
                            <button class="btn btn-primary" onclick="showTab('upload')">
                                <i class="fas fa-camera"></i> Загрузить тестовое фото
                            </button>
                            <button class="btn btn-success" onclick="showTab('register')">
                                <i class="fas fa-user-plus"></i> Зарегистрировать студента
                            </button>
                            <button class="btn btn-outline" onclick="refreshDashboard()">
                                <i class="fas fa-sync-alt"></i> Обновить данные
                            </button>
                        </div>
                    </div>
                    
                    <!-- Recent Activity Card -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-clock"></i>
                                </div>
                                Последняя активность
                            </div>
                        </div>
                        <div class="history-list" id="recentActivity">
                            <!-- Заполнится JavaScript -->
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Upload Tab -->
            <div id="upload" class="tab-content">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <div class="card-icon">
                                <i class="fas fa-camera"></i>
                            </div>
                            Имитация работы ESP32-CAM
                        </div>
                    </div>
                    
                    <p style="margin-bottom: 20px; color: var(--gray);">
                        Выберите фото для загрузки. Это имитирует отправку фото с устройства ESP32-CAM.
                    </p>
                    
                    <div class="form-group">
                        <label class="form-label">ID устройства</label>
                        <input type="text" id="deviceId" class="form-control" value="ESP32_CAM_01" placeholder="Введите ID устройства">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Выберите фото</label>
                        <input type="file" id="uploadFile" class="file-input" accept="image/*">
                        <label for="uploadFile" class="file-label">
                            <i class="fas fa-cloud-upload-alt" style="font-size: 2rem; color: var(--primary); margin-bottom: 10px; display: block;"></i>
                            <span style="font-weight: 600;">Нажмите для выбора фото</span><br>
                            <span style="font-size: 0.9rem; color: var(--gray);">Поддерживаются JPG, PNG форматы</span>
                        </label>
                        <div id="fileName" style="margin-top: 10px; font-size: 0.9rem;"></div>
                    </div>
                    
                    <button class="btn btn-primary" onclick="uploadPhoto()" style="width: 100%;">
                        <i class="fas fa-paper-plane"></i> Отправить фото на сервер
                    </button>
                    
                    <div id="uploadResult" class="result-box" style="display: none;"></div>
                </div>
            </div>
            
            <!-- Register Tab -->
            <div id="register" class="tab-content">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <div class="card-icon">
                                <i class="fas fa-user-graduate"></i>
                            </div>
                            Регистрация нового студента
                        </div>
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">ФИО студента</label>
                        <input type="text" id="studentName" class="form-control" placeholder="Введите полное имя">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Студенческий ID</label>
                        <input type="text" id="studentId" class="form-control" placeholder="Например: ST2023001">
                    </div>
                    
                    <div class="form-group">
                        <label class="form-label">Фото студента</label>
                        <input type="file" id="studentPhoto" class="file-input" accept="image/*">
                        <label for="studentPhoto" class="file-label">
                            <i class="fas fa-user-circle" style="font-size: 2rem; color: var(--primary); margin-bottom: 10px; display: block;"></i>
                            <span style="font-weight: 600;">Выберите фото лица студента</span><br>
                            <span style="font-size: 0.9rem; color: var(--gray);">Лицо должно быть хорошо видно</span>
                        </label>
                        <div id="studentFileName" style="margin-top: 10px; font-size: 0.9rem;"></div>
                    </div>
                    
                    <button class="btn btn-success" onclick="registerStudent()" style="width: 100%;">
                        <i class="fas fa-save"></i> Зарегистрировать студента
                    </button>
                    
                    <div id="registerResult" class="result-box" style="display: none;"></div>
                </div>
            </div>
            
            <!-- ESP32 Control Tab -->
            <div id="esp32-control" class="tab-content">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <div class="card-icon">
                                <i class="fas fa-camera-retro"></i>
                            </div>
                            Управление ESP32-CAM
                        </div>
                    </div>
                    
                    <p style="margin-bottom: 20px; color: var(--gray);">
                        Отправьте команду ESP32-CAM для съемки фото через WebSocket
                    </p>
                    
                    <div style="text-align: center;">
                        <button class="btn btn-primary" onclick="capturePhoto()" style="padding: 15px 30px; font-size: 1.2rem;">
                            <i class="fas fa-camera"></i> Сделать фото на ESP32
                        </button>
                    </div>
                    
                    <div id="captureStatus" style="margin-top: 20px;"></div>
                    
                    <div style="margin-top: 20px; padding: 15px; background: var(--light); border-radius: 8px;">
                        <h4><i class="fas fa-info-circle"></i> Инструкция:</h4>
                        <ol style="margin-left: 20px; margin-top: 10px;">
                            <li>Убедитесь, что ESP32 подключен к WiFi</li>
                            <li>ESP32 должен быть доступен по IP: <code id="serverIp">192.168.1.100:8000</code></li>
                            <li>ESP32 должен подключиться к WebSocket: ws://[IP]:8000/ws/esp32</li>
                            <li>Нажмите кнопку "Сделать фото"</li>
                            <li>ESP32 получит команду через WebSocket</li>
                            <li>Результат появится в истории</li>
                        </ol>
                    </div>
                    
                    <div style="margin-top: 20px;">
                        <h4><i class="fas fa-plug"></i> Статус подключения:</h4>
                        <div id="connectionStatus" class="result-box" style="margin-top: 10px;">
                            <p>Подключенные устройства: <span id="connectedCount">0</span></p>
                        </div>
                        <button class="btn btn-outline" onclick="checkConnections()" style="margin-top: 10px;">
                            <i class="fas fa-sync-alt"></i> Проверить подключения
                        </button>
                    </div>
                </div>
            </div>
            
            <!-- History Tab -->
            <div id="history" class="tab-content">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-history"></i>
                                </div>
                                История распознаваний
                                <span class="badge badge-success" style="margin-left: auto;" id="historyCount">0 записей</span>
                            </div>
                        </div>
                    </div>
                    
                    <button class="btn btn-outline" onclick="loadHistory()" style="margin-bottom: 20px;">
                        <i class="fas fa-sync-alt"></i> Обновить историю
                    </button>
                    
                    <div id="historyContent" class="history-list">
                        <!-- История загрузится здесь -->
                    </div>
                </div>
            </div>
            
            <!-- Stats Tab -->
            <div id="stats" class="tab-content">
                <div class="dashboard-grid">
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-chart-pie"></i>
                                </div>
                                Общая статистика
                            </div>
                        </div>
                        <div id="statsContent">
                            <!-- Статистика загрузится здесь -->
                        </div>
                    </div>
                    
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">
                                <div class="card-icon">
                                    <i class="fas fa-users"></i>
                                </div>
                                Список студентов
                            </div>
                        </div>
                        <div id="studentsList" style="max-height: 400px; overflow-y: auto;">
                            <!-- Список студентов -->
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Attendance Tab -->
            <div id="attendance" class="tab-content">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <div class="card-icon">
                                <i class="fas fa-clipboard-list"></i>
                            </div>
                            Журнал посещаемости/распознаваний
                        </div>
                    </div>
                    
                    <div style="display: flex; gap: 15px; margin-bottom: 20px;">
                        <div>
                            <label class="form-label">С:</label>
                            <input type="date" id="dateFrom" class="form-control">
                        </div>
                        <div>
                            <label class="form-label">По:</label>
                            <input type="date" id="dateTo" class="form-control">
                        </div>
                        <div>
                            <label class="form-label">Студент:</label>
                            <select id="studentFilter" class="form-control">
                                <option value="">Все студенты</option>
                            </select>
                        </div>
                        <button class="btn btn-primary" onclick="loadAttendanceReport()" style="align-self: flex-end;">
                            <i class="fas fa-search"></i> Поиск
                        </button>
                    </div>
                    
                    <div id="attendanceReport">
                        <!-- Отчет загрузится здесь -->
                    </div>
                </div>
            </div>
        </div>

        <script src="/static/js/app.js"></script>
    </body>
    </html>
    """
# API для проверки здоровья
@app.get("/api/health")
async def health_check():
    # Получаем информацию о системе распознавания
    stats = face_system.get_stats()
    
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "server": "IoT Face System with DeepFace Recognition",
        "version": "5.0",
        "database": {
            "students": len(database.get("students", [])),
            "recognitions": len(database.get("recognitions", [])),
            "total_uploads": database.get("stats", {}).get("total_uploads", 0)
        },
        "face_recognition": stats,
        "websocket_connections": len(manager.active_connections)
    }

@app.post("/api/capture")
async def capture_photo():
    """
    Команда для ESP32 сделать фото через WebSocket.
    """
    try:
        # Отправляем команду всем подключенным ESP32
        if manager.active_connections:
            await manager.broadcast("CAPTURE")
            return {
                "status": "success",
                "message": f"Команда отправлена на {len(manager.active_connections)} устройств",
                "timestamp": datetime.now().isoformat(),
                "connected_devices": len(manager.active_connections)
            }
        else:
            return {
                "status": "error",
                "message": "Нет подключенных устройств ESP32",
                "timestamp": datetime.now().isoformat(),
                "connected_devices": 0
            }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# API для проверки подключенных устройств
@app.get("/api/connected-devices")
async def get_connected_devices():
    return {
        "count": len(manager.active_connections),
        "timestamp": datetime.now().isoformat()
    }

# API для загрузки фото С РАСПОЗНАВАНИЕМ
@app.post("/api/upload")
async def upload_photo(
    device_id: str = Form("ESP32_CAM_01"),
    file: UploadFile = File(...)
):
    try:
        # Генерируем имя файла
        file_ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{file_ext}"
        filepath = f"uploads/{filename}"
        
        # Сохраняем файл
        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)
        
        # РАСПОЗНАВАНИЕ ЛИЦ
        recognition_results = face_system.recognize_faces(filepath)
        
        # Создаем отладочное изображение с выделенными лицами
        debug_filename = f"debug_{filename}"
        debug_filepath = f"debug_faces/{debug_filename}"
        face_system.draw_faces_on_image(filepath, debug_filepath)
        
        # Определяем, был ли кто-то распознан
        recognized = any(result.get("recognized", False) for result in recognition_results)
        student_id = None
        confidence = 0.0
        
        if recognition_results and recognition_results[0].get("recognized", False):
            student_id = recognition_results[0].get("student_id")
            confidence = recognition_results[0].get("confidence", 0.0)
        
        # Создаем запись в базе
        recognition = {
            "id": str(uuid.uuid4()),
            "device_id": device_id,
            "filename": filename,
            "photo_path": filename,
            "timestamp": datetime.now().isoformat(),
            "size_bytes": len(content),
            "recognized": recognized,
            "student_id": student_id,
            "confidence": confidence,
            "face_count": len(recognition_results)
        }
        
        database["recognitions"].append(recognition)
        database["stats"]["total_uploads"] = len(database["recognitions"])
        save_database(database)
        
        # Формируем ответ
        response_data = {
            "status": "success",
            "message": "Фото успешно загружено и обработано",
            "filename": filename,
            "filepath": f"/uploads/{filename}",
            "device_id": device_id,
            "timestamp": recognition["timestamp"],
            "size_bytes": len(content),
            "recognition_results": recognition_results,
            "face_count": len(recognition_results),
            "debug_image": f"/debug_faces/{debug_filename}" if os.path.exists(debug_filepath) else None
        }
        
        return response_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/recognition-stats")
async def get_recognition_stats():
    """Статистика системы распознавания"""
    stats = face_system.get_stats()
    
    # Добавляем информацию о последних распознаваниях
    recognitions = database.get("recognitions", [])
    recent_recognitions = recognitions[-10:] if recognitions else []
    
    # Подсчитываем статистику
    recognized_count = sum(1 for r in recognitions if r.get("recognized", False))
    unknown_count = len(recognitions) - recognized_count
    
    return {
        "system_stats": stats,
        "recognition_stats": {
            "total_recognitions": len(recognitions),
            "recognized_faces": recognized_count,
            "unknown_faces": unknown_count,
            "recognition_rate": recognized_count / len(recognitions) if recognitions else 0
        },
        "recent_activity": recent_recognitions
    }

# API для поиска студента по ID
@app.get("/api/student/{student_id}")
async def get_student_by_id(student_id: str):
    """Получить информацию о студенте по ID"""
    for student in database.get("students", []):
        if student["student_id"] == student_id:
            # Добавляем статистику распознаваний для этого студента
            student_recognitions = [
                r for r in database.get("recognitions", [])
                if r.get("student_id") == student_id
            ]
            
            student_data = student.copy()
            student_data["recognition_count"] = len(student_recognitions)
            student_data["last_recognition"] = (
                student_recognitions[-1]["timestamp"] if student_recognitions else None
            )
            student_data["average_confidence"] = (
                sum(r.get("confidence", 0) for r in student_recognitions) / 
                len(student_recognitions) if student_recognitions else 0
            )
            
            return student_data
    
    raise HTTPException(status_code=404, detail="Студент не найден")

# API для получения журнала посещаемости
@app.get("/api/attendance")
async def get_attendance_report(
    date_from: str = None,
    date_to: str = None,
    student_id: str = None
):
    """Отчет о посещаемости/распознаваниях"""
    recognitions = database.get("recognitions", [])
    
    # Фильтрация
    filtered = []
    for rec in recognitions:
        # Фильтр по дате
        if date_from and rec["timestamp"] < date_from:
            continue
        if date_to and rec["timestamp"] > date_to:
            continue
        # Фильтр по студенту
        if student_id and rec.get("student_id") != student_id:
            continue
        
        filtered.append(rec)
    
    # Группировка по студентам
    attendance_by_student = {}
    for rec in filtered:
        if rec.get("recognized") and rec.get("student_id"):
            student_id = rec["student_id"]
            if student_id not in attendance_by_student:
                # Находим информацию о студенте
                student_info = None
                for student in database.get("students", []):
                    if student["student_id"] == student_id:
                        student_info = student
                        break
                
                attendance_by_student[student_id] = {
                    "student_info": student_info,
                    "recognitions": [],
                    "count": 0,
                    "last_seen": None,
                    "average_confidence": 0
                }
            
            attendance_by_student[student_id]["recognitions"].append(rec)
            attendance_by_student[student_id]["count"] += 1
            attendance_by_student[student_id]["last_seen"] = rec["timestamp"]
    
    # Расчет средней уверенности
    for student_id, data in attendance_by_student.items():
        if data["recognitions"]:
            total_confidence = sum(r.get("confidence", 0) for r in data["recognitions"])
            data["average_confidence"] = total_confidence / len(data["recognitions"])
    
    return {
        "total_records": len(filtered),
        "period": {
            "from": date_from,
            "to": date_to
        },
        "attendance_by_student": attendance_by_student,
        "summary": {
            "unique_students": len(attendance_by_student),
            "total_recognitions": sum(data["count"] for data in attendance_by_student.values()),
            "recognition_rate": len([r for r in filtered if r.get("recognized")]) / len(filtered) if filtered else 0
        }
    }

# API для регистрации студента С РАСПОЗНАВАНИЕМ
@app.post("/api/register")
async def register_student(
    name: str = Form(...),
    student_id: str = Form(...),
    file: UploadFile = File(...)
):
    try:
        # Сохраняем фото студента
        file_ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
        filename = f"student_{student_id}.{file_ext}"
        filepath = f"students/{filename}"
        
        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)
        
        # РЕГИСТРАЦИЯ ЛИЦА В СИСТЕМЕ РАСПОЗНАВАНИЯ
        registration_success = face_system.register_student(student_id, filepath)
        
        if not registration_success:
            return {
                "status": "error",
                "message": "Не удалось зарегистрировать лицо. Убедитесь, что на фото четко видно лицо."
            }
        
        # Создаем запись студента
        student = {
            "id": str(uuid.uuid4()),
            "name": name,
            "student_id": student_id,
            "photo_path": filename,
            "registered_at": datetime.now().isoformat(),
            "face_registered": True
        }
        
        # Проверяем, нет ли уже такого студента
        for s in database["students"]:
            if s["student_id"] == student_id:
                return {
                    "status": "error",
                    "message": f"Студент с ID {student_id} уже зарегистрирован"
                }
        
        database["students"].append(student)
        save_database(database)
        
        return {
            "status": "success",
            "message": f"Студент {name} успешно зарегистрирован в системе распознавания",
            "student": {
                "id": student["id"],
                "name": name,
                "student_id": student_id,
                "photo_url": f"/students/{filename}",
                "face_registered": True
            }
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# API для статистики
@app.get("/api/stats")
async def get_stats():
    return {
        "students_count": len(database.get("students", [])),
        "recognitions_count": len(database.get("recognitions", [])),
        "total_uploads": database.get("stats", {}).get("total_uploads", 0),
        "last_upload": database["recognitions"][-1]["timestamp"] if database.get("recognitions") else None,
        "server_uptime": datetime.now().isoformat(),
        "websocket_connections": len(manager.active_connections)
    }

# API для истории
@app.get("/api/history")
async def get_history(limit: int = 20):
    recognitions = database.get("recognitions", [])
    recent = recognitions[-limit:][::-1] if recognitions else []
    return {
        "recognitions": recent,
        "total": len(recognitions),
        "limit": limit
    }

# API для списка студентов
@app.get("/api/students")
async def get_students():
    return {
        "students": database.get("students", []),
        "count": len(database.get("students", []))
    }

@app.post("/api/register-face")
async def register_face_endpoint(
    student_id: str = Form(...),
    file: UploadFile = File(...)
):
    """Альтернативный эндпоинт для регистрации лиц"""
    try:
        # Сохраняем временный файл
        temp_filename = f"temp_{uuid.uuid4().hex}.jpg"
        temp_path = f"uploads/{temp_filename}"
        
        content = await file.read()
        with open(temp_path, "wb") as f:
            f.write(content)
        
        # Регистрируем лицо
        result = face_system.register_student(student_id, temp_path)
        
        # Удаляем временный файл
        os.remove(temp_path)
        
        return {"success": result}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/clear-face-encodings")
async def clear_face_encodings():
    """Очистить все энкодинги лиц"""
    try:
        success = face_system.clear_all_encodings()
        return {
            "status": "success" if success else "error",
            "message": "Энкодинги лиц очищены" if success else "Ошибка очистки"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Подключаем статические файлы
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.mount("/students", StaticFiles(directory="students"), name="students")
app.mount("/debug_faces", StaticFiles(directory="debug_faces"), name="debug_faces")

# Запуск сервера
if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "="*60)
    print("🚀 ЗАПУСК IOT FACE RECOGNITION SYSTEM v5.0")
    print("="*60)
    print("🎭 СИСТЕМА РАСПОЗНАВАНИЯ ЛИЦ (DeepFace) АКТИВИРОВАНА")
    print("📡 WebSocket сервер доступен по: ws://localhost:8000/ws/esp32")
    print("📊 Статистика распознавания:")
    
    # Получаем статистику из системы
    stats = face_system.get_stats()
    
    # Используем stats вместо прямого доступа к атрибутам
    print(f"   • Зарегистрировано лиц: {stats.get('faces_registered', 0)}")
    print(f"   • Студентов в базе: {len(database.get('students', []))}")
    print(f"   • DeepFace доступен: {stats.get('deepface_available', False)}")
    print(f"   • Подключенных ESP32: {len(manager.active_connections)}")
    
    print("\n🌐 Доступные URL:")
    print(f"   • Веб-интерфейс: http://localhost:8000")
    print(f"   • API здоровье: http://localhost:8000/api/health")
    print(f"   • API загрузка: http://localhost:8000/api/upload")
    print(f"   • API регистрация: http://localhost:8000/api/register")
    print(f"   • WebSocket: ws://localhost:8000/ws/esp32")
    print("\n💡 Инструкция для ESP32:")
    print("   1. Подключитесь к WiFi")
    print("   2. Установите WebSocket соединение с сервером")
    print("   3. Используйте веб-кнопку для управления")
    print("="*60)
    print("⚡ Сервер запущен! Откройте браузер по адресу выше")
    print("="*60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
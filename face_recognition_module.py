# face_recognition_module.py
import os
import pickle
import cv2
import numpy as np
from pathlib import Path
import json

class SimpleFaceRecognizer:
    def __init__(self, data_dir="data/face_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.encodings_file = self.data_dir / "face_encodings.pkl"
        self.metadata_file = self.data_dir / "metadata.json"
        
        self.known_face_encodings = []
        self.known_face_ids = []
        self.known_face_names = []
        
        self.load_encodings()
        self.load_metadata()
    
    def load_encodings(self):
        """Загружаем сохраненные энкодинги лиц"""
        if self.encodings_file.exists():
            with open(self.encodings_file, 'rb') as f:
                data = pickle.load(f)
                self.known_face_encodings = data.get('encodings', [])
                self.known_face_ids = data.get('ids', [])
    
    def load_metadata(self):
        """Загружаем метаданные (имена студентов)"""
        if self.metadata_file.exists():
            with open(self.metadata_file, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)
        else:
            self.metadata = {}
    
    def save_encodings(self):
        """Сохраняем энкодинги в файл"""
        data = {
            'encodings': self.known_face_encodings,
            'ids': self.known_face_ids
        }
        with open(self.encodings_file, 'wb') as f:
            pickle.dump(data, f)
    
    def save_metadata(self):
        """Сохраняем метаданные"""
        with open(self.metadata_file, 'w', encoding='utf-8') as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)
    
    def extract_face_features(self, image_path):
        """
        Простая экстракция признаков лица.
        В реальной системе здесь бы использовалась нейронная сеть.
        """
        try:
            image = cv2.imread(image_path)
            if image is None:
                return None
            
            # Преобразуем в grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Простой детектор лиц (можно заменить на каскады Хаара)
            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            )
            
            faces = face_cascade.detectMultiScale(
                gray, 
                scaleFactor=1.1, 
                minNeighbors=5, 
                minSize=(30, 30)
            )
            
            if len(faces) == 0:
                return None
            
            # Берем первое найденное лицо
            x, y, w, h = faces[0]
            face_roi = gray[y:y+h, x:x+w]
            
            # Ресайз до стандартного размера
            face_resized = cv2.resize(face_roi, (100, 100))
            
            # Нормализация
            face_normalized = face_resized.astype(np.float32) / 255.0
            
            # Flatten в вектор признаков
            features = face_normalized.flatten()
            
            return features
            
        except Exception as e:
            print(f"Ошибка при извлечении признаков: {e}")
            return None
    
    def register_student(self, student_id, image_path, student_name=None):
        """Регистрируем лицо студента"""
        try:
            features = self.extract_face_features(image_path)
            if features is None:
                print(f"Не удалось извлечь признаки лица для {student_id}")
                return False
            
            self.known_face_encodings.append(features)
            self.known_face_ids.append(student_id)
            
            # Сохраняем метаданные
            if student_name:
                self.metadata[student_id] = {
                    'name': student_name,
                    'registered_at': os.path.getctime(image_path)
                }
            
            self.save_encodings()
            self.save_metadata()
            
            print(f"✅ Студент {student_id} успешно зарегистрирован")
            print(f"📊 Всего зарегистрировано лиц: {len(self.known_face_ids)}")
            return True
            
        except Exception as e:
            print(f"Ошибка при регистрации: {e}")
            return False
    
    def recognize_faces(self, image_path):
        """Распознаем лица на изображении"""
        results = []
        
        try:
            features = self.extract_face_features(image_path)
            if features is None:
                print("⚠️ Лица не найдены на изображении")
                return [{
                    "recognized": False,
                    "message": "Лицо не найдено на фото"
                }]
            
            if len(self.known_face_encodings) == 0:
                print("⚠️ Нет зарегистрированных лиц для сравнения")
                return [{
                    "recognized": False,
                    "message": "Нет зарегистрированных лиц в базе"
                }]
            
            # Простое сравнение признаков (евклидово расстояние)
            best_match_id = None
            best_distance = float('inf')
            
            for i, known_features in enumerate(self.known_face_encodings):
                # Евклидово расстояние между векторами признаков
                distance = np.linalg.norm(features - known_features)
                
                # Устанавливаем порог
                if distance < best_distance and distance < 0.8:  # Порог можно настроить
                    best_distance = distance
                    best_match_id = self.known_face_ids[i]
            
            if best_match_id:
                # Получаем имя студента из метаданных
                student_name = self.metadata.get(best_match_id, {}).get('name', 'Неизвестный')
                
                results.append({
                    "recognized": True,
                    "student_id": best_match_id,
                    "name": student_name,
                    "confidence": max(0, 1 - best_distance),  # Преобразуем расстояние в уверенность
                    "message": f"Распознан: {student_name} ({best_match_id})"
                })
                print(f"✅ Распознан студент: {student_name} ({best_match_id})")
            else:
                results.append({
                    "recognized": False,
                    "message": "Лицо не распознано (нет совпадений)"
                })
                print("❌ Лицо не распознано")
            
            return results
            
        except Exception as e:
            print(f"Ошибка при распознавании: {e}")
            return [{
                "recognized": False,
                "message": f"Ошибка: {str(e)}"
            }]
    
    def draw_faces_on_image(self, input_path, output_path):
        """Рисуем рамки вокруг лиц на изображении (для отладки)"""
        try:
            image = cv2.imread(input_path)
            if image is None:
                return False
            
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            )
            
            faces = face_cascade.detectMultiScale(
                gray, 
                scaleFactor=1.1, 
                minNeighbors=5, 
                minSize=(30, 30)
            )
            
            for (x, y, w, h) in faces:
                cv2.rectangle(image, (x, y), (x+w, y+h), (0, 255, 0), 2)
            
            cv2.imwrite(output_path, image)
            print(f"📸 Отладочное изображение сохранено: {output_path}")
            return True
            
        except Exception as e:
            print(f"Ошибка при создании отладочного изображения: {e}")
            return False
    
    def get_stats(self):
        """Возвращаем статистику системы"""
        return {
            "faces_registered": len(self.known_face_ids),
            "students_in_db": len(self.metadata),
            "system_status": "active",
            "model": "SimpleFaceRecognizer v1.0"
        }
    
    def clear_all_encodings(self):
        """Очищаем все сохраненные энкодинги"""
        self.known_face_encodings = []
        self.known_face_ids = []
        self.metadata = {}
        
        # Удаляем файлы
        if self.encodings_file.exists():
            self.encodings_file.unlink()
        if self.metadata_file.exists():
            self.metadata_file.unlink()
        
        print("🧹 Все энкодинги очищены")
        return True
    
    def get_registered_students(self):
        """Получаем список всех зарегистрированных студентов"""
        students = []
        for student_id, info in self.metadata.items():
            students.append({
                'student_id': student_id,
                'name': info.get('name', 'Неизвестно'),
                'registered_at': info.get('registered_at')
            })
        return students

# Создаем глобальный экземпляр системы распознавания
face_system = SimpleFaceRecognizer()

# Проверяем работу системы при импорте
if __name__ == "__main__":
    print("🧠 Система распознавания лиц инициализирована")
    stats = face_system.get_stats()
    print(f"📊 Статистика: {stats}")
// Глобальные переменные
let currentTab = 'dashboard';
let isLoading = false;

// Показ вкладок
function showTab(tabId) {
    // Скрыть все вкладки
    document.querySelectorAll('.tab-content').forEach(el => {
        el.classList.remove('active');
    });
    document.querySelectorAll('.tab').forEach(el => {
        el.classList.remove('active');
    });
    
    // Показать выбранную вкладку
    const tabElement = document.getElementById(tabId);
    if (tabElement) {
        tabElement.classList.add('active');
    }
    
    // Активировать кнопку вкладки
    const tabButtons = document.querySelectorAll('.tab');
    tabButtons.forEach(btn => {
        if (btn.getAttribute('onclick')?.includes(tabId)) {
            btn.classList.add('active');
        }
    });
    
    currentTab = tabId;
    
    // Обновить данные на вкладке
    if (tabId === 'dashboard') {
        refreshDashboard();
    } else if (tabId === 'history') {
        loadHistory();
    } else if (tabId === 'stats') {
        loadStats();
    } else if (tabId === 'attendance') {
        loadAttendanceReport();
    }
}

// Обновление дашборда
async function refreshDashboard() {
    try {
        // Показываем индикатор загрузки
        const quickStats = document.getElementById('quickStats');
        const recentActivity = document.getElementById('recentActivity');
        
        if (quickStats) quickStats.innerHTML = '<div class="loading"></div> Загрузка...';
        if (recentActivity) recentActivity.innerHTML = '<div class="loading"></div> Загрузка...';
        
        // Загружаем статистику
        const statsResponse = await fetch('/api/stats');
        const stats = await statsResponse.json();
        
        // Заполняем быструю статистику
        if (quickStats) {
            quickStats.innerHTML = `
                <div class="stat-card">
                    <div class="stat-number">${stats.students_count}</div>
                    <div class="stat-label">Студентов</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${stats.recognitions_count}</div>
                    <div class="stat-label">Распознаваний</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${stats.total_uploads}</div>
                    <div class="stat-label">Загрузок</div>
                </div>
            `;
        }
        
        // Загружаем последнюю активность
        const historyResponse = await fetch('/api/history?limit=5');
        const history = await historyResponse.json();
        
        if (recentActivity) {
            if (history.recognitions.length > 0) {
                let html = '';
                history.recognitions.forEach(rec => {
                    const time = new Date(rec.timestamp).toLocaleTimeString();
                    const date = new Date(rec.timestamp).toLocaleDateString();
                    html += `
                        <div class="history-item">
                            <img src="/uploads/${rec.photo_path}" alt="Фото" onerror="this.src='https://via.placeholder.com/60?text=No+Image'">
                            <div class="history-info">
                                <div style="font-weight: 600;">${rec.device_id}</div>
                                <div class="history-time">${date} ${time}</div>
                            </div>
                            <span class="badge ${rec.recognized ? 'badge-success' : 'badge-warning'}">
                                ${rec.recognized ? '✓' : '?'}
                            </span>
                        </div>
                    `;
                });
                recentActivity.innerHTML = html;
            } else {
                recentActivity.innerHTML = '<p style="text-align: center; color: var(--gray);">Нет данных об активности</p>';
            }
        }
        
    } catch (error) {
        console.error('Ошибка обновления дашборда:', error);
        showError('Не удалось обновить дашборд: ' + error);
    }
}

// Загрузка фото
async function uploadPhoto() {
    if (isLoading) return;
    
    const fileInput = document.getElementById('uploadFile');
    const deviceIdInput = document.getElementById('deviceId');
    const resultDiv = document.getElementById('uploadResult');
    
    if (!fileInput || !fileInput.files[0]) {
        alert('Пожалуйста, выберите фото для загрузки!');
        return;
    }
    
    const deviceId = deviceIdInput ? deviceIdInput.value : 'ESP32_CAM_01';
    
    isLoading = true;
    setLoading(true);
    
    try {
        const formData = new FormData();
        formData.append('device_id', deviceId);
        formData.append('file', fileInput.files[0]);
        
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        displayUploadResult(data, resultDiv);
        
        // Очищаем поле файла
        fileInput.value = '';
        const fileName = document.getElementById('fileName');
        if (fileName) fileName.textContent = '';
        
        // Обновляем дашборд
        refreshDashboard();
        
    } catch (error) {
        console.error('Ошибка при загрузке:', error);
        showError('Ошибка при загрузке фото: ' + error.message, resultDiv);
    } finally {
        isLoading = false;
        setLoading(false);
    }
}

// Отображение результата загрузки
function displayUploadResult(data, resultDiv) {
    if (!resultDiv) return;
    
    let resultHTML = `
        <div class="result-title">
            <i class="fas fa-check-circle" style="color: var(--success);"></i>
            Фото успешно загружено и обработано!
        </div>
        <p><strong>Имя файла:</strong> ${data.filename}</p>
        <p><strong>Устройство:</strong> ${data.device_id}</p>
        <p><strong>Время:</strong> ${new Date(data.timestamp).toLocaleString()}</p>
        <p><strong>Размер:</strong> ${Math.round(data.size_bytes / 1024)} KB</p>
    `;
    
    // Добавляем информацию о распознавании
    if (data.recognition_results && data.recognition_results.length > 0) {
        resultHTML += `<div style="margin-top: 20px;">
            <h4 style="margin-bottom: 10px;">
                <i class="fas fa-search"></i> Результаты распознавания
                <span class="face-count">${data.recognition_results.length} лиц</span>
            </h4>`;
        
        data.recognition_results.forEach((result, idx) => {
            if (result.recognized) {
                resultHTML += `
                    <div class="recognition-result recognition-success">
                        <div style="display: flex; align-items: center; justify-content: space-between;">
                            <div>
                                <i class="fas fa-user-check" style="font-size: 1.5rem;"></i>
                                <strong style="margin-left: 10px;">Распознан: ${result.name}</strong>
                            </div>
                            <span style="background: white; color: #4361ee; padding: 5px 10px; border-radius: 15px; font-weight: bold;">
                                ${(result.confidence * 100).toFixed(1)}%
                            </span>
                        </div>
                        <div style="margin-top: 10px;">
                            ID студента: ${result.student_id}<br>
                            Уверенность: ${getConfidenceText(result.confidence)}
                        </div>
                    </div>
                `;
            } else {
                resultHTML += `
                    <div class="recognition-result recognition-unknown">
                        <div style="display: flex; align-items: center;">
                            <i class="fas fa-user-times" style="font-size: 1.5rem;"></i>
                            <strong style="margin-left: 10px;">Неизвестное лицо #${idx + 1}</strong>
                        </div>
                        <div style="margin-top: 10px;">
                            Лицо не найдено в базе данных
                        </div>
                    </div>
                `;
            }
        });
        
        resultHTML += `</div>`;
    } else {
        resultHTML += `
            <div class="recognition-result recognition-unknown" style="margin-top: 20px;">
                <i class="fas fa-exclamation-triangle"></i>
                <strong>Лица не обнаружены</strong>
                <p style="margin-top: 5px;">На фото не найдено лиц для распознавания</p>
            </div>
        `;
    }
    
    // Добавляем изображение
    resultHTML += `
        <div style="margin-top: 20px;">
            <h4><i class="fas fa-image"></i> Загруженное фото:</h4>
            <img src="${data.filepath}" style="max-width: 100%; border-radius: 8px; border: 2px solid #e9ecef;"
                 onerror="this.src='https://via.placeholder.com/400?text=Image+Error'">
        </div>
    `;
    
    // Если есть отладочное изображение с выделенными лицами
    if (data.debug_image) {
        resultHTML += `
            <div style="margin-top: 20px;">
                <h4><i class="fas fa-eye"></i> Обнаруженные лица:</h4>
                <img src="${data.debug_image}" style="max-width: 100%; border-radius: 8px; border: 2px solid #4cc9f0;"
                     onerror="this.src='https://via.placeholder.com/400?text=Debug+Image+Error'">
                <p style="font-size: 0.9rem; color: var(--gray); margin-top: 5px;">
                    Зеленые прямоугольники показывают обнаруженные лица
                </p>
            </div>
        `;
    }
    
    resultDiv.innerHTML = resultHTML;
    resultDiv.className = 'result-box result-success';
    resultDiv.style.display = 'block';
}

// Регистрация студента
async function registerStudent() {
    if (isLoading) return;
    
    const nameInput = document.getElementById('studentName');
    const idInput = document.getElementById('studentId');
    const fileInput = document.getElementById('studentPhoto');
    const resultDiv = document.getElementById('registerResult');
    
    if (!nameInput || !nameInput.value || !idInput || !idInput.value) {
        alert('Пожалуйста, заполните все текстовые поля!');
        return;
    }
    
    if (!fileInput || !fileInput.files[0]) {
        alert('Пожалуйста, выберите фото студента!');
        return;
    }
    
    isLoading = true;
    setLoading(true);
    
    try {
        const formData = new FormData();
        formData.append('name', nameInput.value);
        formData.append('student_id', idInput.value);
        formData.append('file', fileInput.files[0]);
        
        const response = await fetch('/api/register', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.status === 'success') {
            resultDiv.innerHTML = `
                <div class="result-title">
                    <i class="fas fa-check-circle" style="color: var(--success);"></i>
                    Студент успешно зарегистрирован!
                </div>
                <p><strong>Имя:</strong> ${data.student.name}</p>
                <p><strong>ID:</strong> ${data.student.student_id}</p>
                <p><strong>Дата регистрации:</strong> ${new Date().toLocaleString()}</p>
                <div style="margin-top: 15px;">
                    <img src="${data.student.photo_url}" style="max-width: 200px; border-radius: 8px; border: 2px solid #e9ecef;"
                         onerror="this.src='https://via.placeholder.com/200?text=Student+Photo'">
                </div>
            `;
            resultDiv.className = 'result-box result-success';
            
            // Очищаем поля формы
            nameInput.value = '';
            idInput.value = '';
            fileInput.value = '';
            const fileName = document.getElementById('studentFileName');
            if (fileName) fileName.textContent = '';
            
        } else {
            resultDiv.innerHTML = `
                <div class="result-title">
                    <i class="fas fa-exclamation-circle" style="color: var(--danger);"></i>
                    Ошибка регистрации
                </div>
                <p>${data.message}</p>
            `;
            resultDiv.className = 'result-box result-error';
        }
        
        resultDiv.style.display = 'block';
        refreshDashboard();
        
    } catch (error) {
        console.error('Ошибка при регистрации:', error);
        showError('Ошибка при регистрации студента: ' + error.message, resultDiv);
    } finally {
        isLoading = false;
        setLoading(false);
    }
}

// Функция для отправки команды на съемку
async function capturePhoto() {
    if (isLoading) return;
    
    isLoading = true;
    setLoading(true);
    
    try {
        const response = await fetch('/api/capture', {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.status === 'success') {
            showNotification('📸 Команда на съемку отправлена ESP32!', 'success');
            
            // Показываем статус ожидания
            document.getElementById('captureStatus').innerHTML = `
                <div class="recognition-result" style="background: linear-gradient(135deg, #ffc107 0%, #ff9800 100%);">
                    <i class="fas fa-hourglass-half"></i>
                    <strong>Ожидание фото от ESP32...</strong>
                    <p style="margin-top: 5px;">ESP32 должен сделать фото и отправить его на сервер</p>
                </div>
            `;
            
            // Периодически проверяем статус
            checkCaptureStatus();
        } else {
            showNotification('❌ Ошибка отправки команды', 'error');
        }
        
    } catch (error) {
        console.error('Ошибка при отправке команды:', error);
        showNotification('❌ Ошибка: ' + error.message, 'error');
    } finally {
        isLoading = false;
        setLoading(false);
    }
}

// Проверка статуса съемки
async function checkCaptureStatus() {
    try {
        const response = await fetch('/api/capture-status');
        const data = await response.json();
        
        if (data.status === 'pending') {
            // Продолжаем проверять каждые 3 секунды
            setTimeout(checkCaptureStatus, 3000);
        } else {
            // Обновляем интерфейс, если фото получено
            refreshDashboard();
            loadHistory();
        }
        
    } catch (error) {
        console.error('Ошибка проверки статуса:', error);
    }
}

// Функция для показа уведомлений
function showNotification(message, type = 'info') {
    // Создаем элемент уведомления
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 15px 20px;
        border-radius: 8px;
        color: white;
        font-weight: bold;
        z-index: 1000;
        animation: slideIn 0.3s ease;
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    `;
    
    if (type === 'success') {
        notification.style.background = 'linear-gradient(135deg, #4cc9f0 0%, #4361ee 100%)';
    } else if (type === 'error') {
        notification.style.background = 'linear-gradient(135deg, #f72585 0%, #7209b7 100%)';
    } else {
        notification.style.background = 'linear-gradient(135deg, #ffc107 0%, #ff9800 100%)';
    }
    
    notification.innerHTML = `
        <div style="display: flex; align-items: center; gap: 10px;">
            ${type === 'success' ? '<i class="fas fa-check-circle"></i>' : 
              type === 'error' ? '<i class="fas fa-exclamation-circle"></i>' : 
              '<i class="fas fa-info-circle"></i>'}
            <span>${message}</span>
        </div>
    `;
    
    document.body.appendChild(notification);
    
    // Удаляем через 5 секунд
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 300);
    }, 5000);
}

// Загрузка отчета о посещаемости
async function loadAttendanceReport() {
    try {
        const dateFrom = document.getElementById('dateFrom').value;
        const dateTo = document.getElementById('dateTo').value;
        const studentId = document.getElementById('studentFilter').value;
        
        let url = '/api/attendance?';
        if (dateFrom) url += `date_from=${dateFrom}&`;
        if (dateTo) url += `date_to=${dateTo}&`;
        if (studentId) url += `student_id=${studentId}`;
        
        const response = await fetch(url);
        const data = await response.json();
        
        displayAttendanceReport(data);
        
    } catch (error) {
        console.error('Ошибка загрузки отчета:', error);
        showError('Не удалось загрузить отчет: ' + error.message);
    }
}

// Отображение отчета о посещаемости
function displayAttendanceReport(data) {
    const reportDiv = document.getElementById('attendanceReport');
    
    if (!data.attendance_by_student || Object.keys(data.attendance_by_student).length === 0) {
        reportDiv.innerHTML = `
            <div class="recognition-result recognition-unknown">
                <i class="fas fa-info-circle"></i>
                <strong>Нет данных за выбранный период</strong>
            </div>
        `;
        return;
    }
    
    let html = `
        <div style="margin-bottom: 20px;">
            <h4><i class="fas fa-chart-bar"></i> Сводка:</h4>
            <div class="stats-grid">
                <div class="stat-card">
                    <div class="stat-number">${data.summary.unique_students}</div>
                    <div class="stat-label">Уникальных студентов</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${data.summary.total_recognitions}</div>
                    <div class="stat-label">Всего распознаваний</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number">${(data.summary.recognition_rate * 100).toFixed(1)}%</div>
                    <div class="stat-label">Процент распознавания</div>
                </div>
            </div>
        </div>
        
        <h4><i class="fas fa-users"></i> Детали по студентам:</h4>
    `;
    
    Object.entries(data.attendance_by_student).forEach(([studentId, studentData]) => {
        const student = studentData.student_info;
        if (!student) return;
        
        html += `
            <div class="card" style="margin-bottom: 15px;">
                <div class="card-header" style="padding: 15px;">
                    <div style="display: flex; align-items: center; justify-content: space-between;">
                        <div>
                            <strong>${student.name}</strong>
                            <span style="color: var(--gray); margin-left: 10px;">ID: ${studentId}</span>
                        </div>
                        <span class="badge badge-success">
                            ${studentData.count} распознаваний
                        </span>
                    </div>
                </div>
                <div style="padding: 15px;">
                    <div style="display: flex; align-items: center; gap: 20px; margin-bottom: 15px;">
                        <img src="${student.photo_url}" style="width: 100px; height: 100px; border-radius: 8px; object-fit: cover;"
                             onerror="this.src='https://via.placeholder.com/100'">
                        <div>
                            <p><strong>Средняя уверенность:</strong> ${(studentData.average_confidence * 100).toFixed(1)}%</p>
                            <p><strong>Последний раз:</strong> ${new Date(studentData.last_seen).toLocaleString()}</p>
                        </div>
                    </div>
                    
                    <h5 style="margin-bottom: 10px;">Последние распознавания:</h5>
                    <div style="max-height: 200px; overflow-y: auto;">
        `;
        
        studentData.recognitions.slice(-5).forEach(rec => {
            html += `
                <div style="display: flex; justify-content: space-between; padding: 8px; border-bottom: 1px solid #eee;">
                    <div>
                        <i class="fas fa-camera"></i> ${new Date(rec.timestamp).toLocaleString()}
                        <span style="margin-left: 10px; color: var(--gray);">${rec.device_id}</span>
                    </div>
                    <div>
                        <span class="badge ${rec.confidence > 0.8 ? 'badge-success' : 'badge-warning'}">
                            ${(rec.confidence * 100).toFixed(1)}%
                        </span>
                    </div>
                </div>
            `;
        });
        
        html += `
                    </div>
                </div>
            </div>
        `;
    });
    
    reportDiv.innerHTML = html;
}

// Загрузка списка студентов для фильтра
async function loadStudentsForFilter() {
    try {
        const response = await fetch('/api/students');
        const data = await response.json();
        
        const select = document.getElementById('studentFilter');
        select.innerHTML = '<option value="">Все студенты</option>';
        
        data.students.forEach(student => {
            const option = document.createElement('option');
            option.value = student.student_id;
            option.textContent = `${student.name} (${student.student_id})`;
            select.appendChild(option);
        });
        
    } catch (error) {
        console.error('Ошибка загрузки студентов:', error);
    }
}

// Инициализация фильтров
async function initAttendanceFilters() {
    // Устанавливаем даты по умолчанию (последние 7 дней)
    const today = new Date();
    const weekAgo = new Date();
    weekAgo.setDate(today.getDate() - 7);
    
    document.getElementById('dateFrom').value = weekAgo.toISOString().split('T')[0];
    document.getElementById('dateTo').value = today.toISOString().split('T')[0];
    
    // Загружаем список студентов
    await loadStudentsForFilter();
    
    // Загружаем отчет по умолчанию
    await loadAttendanceReport();
}

// Загрузка истории
async function loadHistory() {
    try {
        const historyContent = document.getElementById('historyContent');
        const historyCount = document.getElementById('historyCount');
        
        if (historyContent) historyContent.innerHTML = '<div class="loading"></div> Загрузка истории...';
        
        const response = await fetch('/api/history?limit=20');
        const data = await response.json();
        
        if (historyCount) {
            historyCount.textContent = `${data.total} записей`;
        }
        
        if (historyContent) {
            if (data.recognitions.length > 0) {
                let html = '';
                data.recognitions.forEach(rec => {
                    const date = new Date(rec.timestamp);
                    html += `
                        <div class="history-item">
                            <img src="/uploads/${rec.photo_path}" alt="Фото" 
                                 onerror="this.src='https://via.placeholder.com/60?text=No+Image'">
                            <div class="history-info">
                                <div style="font-weight: 600; margin-bottom: 5px;">
                                    ${rec.device_id}
                                    ${rec.student_id ? `→ ${rec.student_id}` : ''}
                                </div>
                                <div style="font-size: 0.9rem; color: var(--gray); margin-bottom: 5px;">
                                    ${date.toLocaleDateString()} ${date.toLocaleTimeString()}
                                </div>
                                <div style="font-size: 0.85rem;">
                                    <span class="badge ${rec.recognized ? 'badge-success' : 'badge-warning'}">
                                        ${rec.recognized ? 'Распознан' : 'Не распознан'}
                                    </span>
                                    ${rec.confidence ? `
                                        <span style="color: var(--success); margin-left: 10px;">
                                            ${(rec.confidence * 100).toFixed(1)}% уверенность
                                        </span>
                                    ` : ''}
                                    ${rec.face_count ? `
                                        <span style="color: var(--gray); margin-left: 10px;">
                                            <i class="fas fa-user"></i> ${rec.face_count} лиц
                                        </span>
                                    ` : ''}
                                </div>
                            </div>
                        </div>
                    `;
                });
                historyContent.innerHTML = html;
            } else {
                historyContent.innerHTML = '<p style="text-align: center; padding: 40px; color: var(--gray);">История распознаваний пуста</p>';
            }
        }
        
    } catch (error) {
        console.error('Ошибка загрузки истории:', error);
        showError('Не удалось загрузить историю: ' + error);
    }
}

// Загрузка статистики
async function loadStats() {
    try {
        const statsContent = document.getElementById('statsContent');
        const studentsList = document.getElementById('studentsList');
        
        if (statsContent) statsContent.innerHTML = '<div class="loading"></div> Загрузка...';
        if (studentsList) studentsList.innerHTML = '<div class="loading"></div> Загрузка...';
        
        const statsResponse = await fetch('/api/stats');
        const stats = await statsResponse.json();
        
        const studentsResponse = await fetch('/api/students');
        const students = await studentsResponse.json();
        
        // Общая статистика
        if (statsContent) {
            statsContent.innerHTML = `
                <div style="display: grid; gap: 15px;">
                    <div style="background: var(--light); padding: 20px; border-radius: 10px;">
                        <div style="font-size: 2.5rem; font-weight: 700; color: var(--primary);">
                            ${stats.students_count}
                        </div>
                        <div style="color: var(--gray);">Зарегистрированных студентов</div>
                    </div>
                    
                    <div style="background: var(--light); padding: 20px; border-radius: 10px;">
                        <div style="font-size: 2.5rem; font-weight: 700; color: var(--success);">
                            ${stats.recognitions_count}
                        </div>
                        <div style="color: var(--gray);">Всего распознаваний</div>
                    </div>
                    
                    <div style="background: var(--light); padding: 20px; border-radius: 10px;">
                        <div style="font-size: 2.5rem; font-weight: 700; color: var(--secondary);">
                            ${stats.total_uploads}
                        </div>
                        <div style="color: var(--gray);">Всего загрузок фото</div>
                    </div>
                </div>
            `;
        }
        
        // Список студентов
        if (studentsList) {
            if (students.students.length > 0) {
                let html = '';
                students.students.forEach(student => {
                    html += `
                        <div class="history-item">
                            <img src="/students/${student.photo_path}" alt="Студент" 
                                 onerror="this.src='https://via.placeholder.com/60?text=Student'">
                            <div class="history-info">
                                <div style="font-weight: 600;">${student.name}</div>
                                <div style="font-size: 0.9rem; color: var(--gray);">ID: ${student.student_id}</div>
                                <div style="font-size: 0.8rem; color: var(--gray);">
                                    <i class="fas fa-calendar"></i> ${new Date(student.registered_at).toLocaleDateString()}
                                    ${student.face_registered ? 
                                        '<span class="badge badge-success" style="margin-left: 10px;">Лицо зарегистрировано</span>' : 
                                        '<span class="badge badge-warning" style="margin-left: 10px;">Только в базе</span>'
                                    }
                                </div>
                            </div>
                        </div>
                    `;
                });
                studentsList.innerHTML = html;
            } else {
                studentsList.innerHTML = '<p style="text-align: center; padding: 20px; color: var(--gray);">Нет зарегистрированных студентов</p>';
            }
        }
        
    } catch (error) {
        console.error('Ошибка загрузки статистики:', error);
        showError('Не удалось загрузить статистику: ' + error);
    }
}

// Вспомогательные функции
function getConfidenceText(confidence) {
    if (confidence >= 0.8) return 'очень высокая';
    if (confidence >= 0.6) return 'высокая';
    if (confidence >= 0.4) return 'средняя';
    return 'низкая';
}

function showError(message, element = null) {
    console.error(message);
    
    if (element) {
        element.innerHTML = `
            <div class="result-title">
                <i class="fas fa-exclamation-circle" style="color: var(--danger);"></i>
                Ошибка
            </div>
            <p>${message}</p>
        `;
        element.className = 'result-box result-error';
        element.style.display = 'block';
    } else {
        alert(message);
    }
}

function setLoading(loading) {
    const buttons = document.querySelectorAll('button');
    buttons.forEach(btn => {
        if (loading) {
            btn.disabled = true;
            if (btn.innerHTML.includes('fa-sync-alt')) {
                btn.innerHTML = btn.innerHTML.replace('fa-sync-alt', 'fa-spinner fa-spin');
            }
        } else {
            btn.disabled = false;
            if (btn.innerHTML.includes('fa-spinner')) {
                btn.innerHTML = btn.innerHTML.replace('fa-spinner fa-spin', 'fa-sync-alt');
            }
        }
    });
}

// Обработчики событий файлов
function setupFileHandlers() {
    const uploadFile = document.getElementById('uploadFile');
    const studentPhoto = document.getElementById('studentPhoto');
    const fileName = document.getElementById('fileName');
    const studentFileName = document.getElementById('studentFileName');
    
    if (uploadFile && fileName) {
        uploadFile.addEventListener('change', function(e) {
            const name = e.target.files[0]?.name || 'Файл не выбран';
            fileName.textContent = `Выбран файл: ${name}`;
        });
    }
    
    if (studentPhoto && studentFileName) {
        studentPhoto.addEventListener('change', function(e) {
            const name = e.target.files[0]?.name || 'Файл не выбран';
            studentFileName.textContent = `Выбран файл: ${name}`;
        });
    }
}

// Проверка здоровья сервера
async function checkHealth() {
    try {
        const response = await fetch('/api/health');
        const data = await response.json();
        console.log('Сервер работает:', data);
        
        // Обновляем статус в интерфейсе
        const statusBadge = document.querySelector('.status-badges');
        if (statusBadge && data.status === 'ok') {
            const serverStatus = statusBadge.querySelector('.server-status');
            if (serverStatus) {
                serverStatus.innerHTML = '<i class="fas fa-circle"></i> Сервер активен';
            }
        }
        
        return true;
    } catch (error) {
        console.error('Сервер не отвечает:', error);
        
        // Показываем ошибку в интерфейсе
        const statusBadge = document.querySelector('.status-badges');
        if (statusBadge) {
            const serverStatus = statusBadge.querySelector('.server-status');
            if (serverStatus) {
                serverStatus.innerHTML = '<i class="fas fa-circle"></i> Сервер не отвечает';
                serverStatus.className = 'badge badge-danger';
            }
        }
        
        return false;
    }
}

// Инициализация при загрузке страницы
function init() {
    console.log('Инициализация приложения...');
    
    // Настраиваем обработчики файлов
    setupFileHandlers();
    
    // Проверяем здоровье сервера
    checkHealth();
    
    // Загружаем дашборд
    refreshDashboard();
    
    // Инициализируем фильтры посещаемости
    initAttendanceFilters();
    
    // Автоматическое обновление дашборда каждые 30 секунд
    setInterval(refreshDashboard, 30000);
    
    // Автоматическая проверка здоровья каждую минуту
    setInterval(checkHealth, 60000);
    
    console.log('Приложение инициализировано');
}

// Экспортируем функции для использования в HTML
window.showTab = showTab;
window.refreshDashboard = refreshDashboard;
window.uploadPhoto = uploadPhoto;
window.registerStudent = registerStudent;
window.loadHistory = loadHistory;
window.loadStats = loadStats;
window.loadAttendanceReport = loadAttendanceReport;
window.initAttendanceFilters = initAttendanceFilters;
window.capturePhoto = capturePhoto;
window.checkConnections = checkConnections;

// Запускаем инициализацию при загрузке DOM
document.addEventListener('DOMContentLoaded', init);
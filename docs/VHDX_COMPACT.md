# Сжатие VHDX файла Docker Desktop WSL2

## Проблема

Файл виртуального диска Docker Desktop WSL2 со временем разрастается и может занимать 100+ GB, даже если реальные данные занимают меньше места.

**Путь к файлу:** `dosker\DockerDesktopWSL\disk\docker_data.vhdx`

## Симптомы

- Docker занимает >100 GB на диске
- После `docker system prune` место не освобождается
- Файл `docker_data.vhdx` имеет большой размер

## Решение

### Шаг 1: Остановить Docker Desktop

```powershell
# Остановка всех процессов Docker
taskkill /F /IM DockerDesktop.exe
taskkill /F /IM DockerDesktopBackend.exe
taskkill /F /IM com.docker.backend.exe
taskkill /F /IM com.docker.frontend.exe

# Остановка WSL
wsl --shutdown
```

### Шаг 2: Запустить diskpart от имени администратора

**Важно:** PowerShell должен быть запущен **от имени администратора**!

```powershell
# Создать скрипт для diskpart
@"
select vdisk file="dosker\DockerDesktopWSL\disk\docker_data.vhdx"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"@ | Out-File -FilePath compact.txt -Encoding ASCII

# Запустить diskpart с правами администратора
Start-Process diskpart -ArgumentList '/s compact.txt' -Verb RunAs -Wait

# Удалить временный файл
del compact.txt
```

### Шаг 3: Проверить результат

```powershell
# Проверить размер файла
dir dosker\DockerDesktopWSL\disk\docker_data.vhdx

# Запустить Docker Desktop
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
```

## Ожидаемый результат

| До сжатия | После сжатия | Освобождено |
|-----------|--------------|-------------|
| 100-120 GB | 15-25 GB | ~80-100 GB |

## Альтернативный способ (через PowerShell Hyper-V)

**Требует прав администратора и включенной функции Hyper-V:**

```powershell
# Остановить Docker и WSL
taskkill /F /IM com.docker.backend.exe
wsl --shutdown

# Сжать VHDX (от администратора!)
Mount-Vhd -Path "dosker\DockerDesktopWSL\disk\docker_data.vhdx" -ReadOnly
Optimize-Vhd -Path "dosker\DockerDesktopWSL\disk\docker_data.vhdx" -Mode Full
Dismount-Vhd -Path "dosker\DockerDesktopWSL\disk\docker_data.vhdx"
```

## Профилактика

### Регулярная очистка Docker

```bash
# Очистка неиспользуемых объектов (безопасно)
docker system prune -f

# Полная очистка (удалит все неиспользуемые образы)
docker system prune -a --volumes -f

# Проверка использования диска
docker system df
```

### Периодичность

- **Очистка Docker:** раз в неделю
- **Сжатие VHDX:** раз в месяц (при активной работе)

## Troubleshooting

### Ошибка: "Файл занят другим процессом"

1. Убедитесь, что все процессы Docker остановлены:
   ```powershell
   tasklist | findstr docker
   ```

2. Остановите WSL:
   ```powershell
   wsl --shutdown
   ```

3. Проверьте, что файл не заблокирован:
   ```powershell
   Get-Process | Where-Object {$_.Path -like "*docker*"}
   ```

### Ошибка: "Нет прав на выполнение задачи"

- Запустите PowerShell **от имени администратора**
- Убедитесь, что функция Hyper-V включена (для метода с Mount-Vhd)

### Файл не сжался

1. Проверьте свободное место на диске H:
2. Убедитесь, что VHDX не повреждён:
   ```powershell
   Test-Vhd -Path "dosker\DockerDesktopWSL\disk\docker_data.vhdx"
   ```

## Примечания

- VHDX файлы WSL2 **автоматически растут**, но **не сжимаются автоматически**
- Сжатие безопасно для данных внутри контейнеров
- После сжатия Docker Desktop продолжит работать нормально

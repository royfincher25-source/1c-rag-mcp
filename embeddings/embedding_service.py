import json
import logging
import os
from typing import List, Optional, Union

import torch
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sentence_transformers import LoggingHandler, SentenceTransformer

app = FastAPI(title="Configurable Embeddings Service",
              description="API for generating embeddings with configurable models")

# Configure logging
# Production-ready logging with configurable level
log_level = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[LoggingHandler()]
)
logger = logging.getLogger(__name__)

# Configuration constants
TEXT_OVERLAP_RATIO = 0.1  # 10% перекрытие для разбиения текстов
DEFAULT_MAX_TEXT_LENGTH = 512  # Максимальная длина текста по умолчанию

# Load configuration


def load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.warning("Config file not found, using default configuration")
        return {
            "model": {
                "name": "all-MiniLM-L6-v2",
                "trust_remote_code": False,
                "default_task": "retrieval.passage"
            },
            "models_info": {
                "all-MiniLM-L6-v2": {
                    "dimensions": 384,
                    "supports_task": False
                }
            }
        }


config = load_config()

# Define request model


class EmbeddingRequest(BaseModel):
    texts: List[str]
    task: str = Field(default=config["model"]["default_task"], description="Task type for embedding")
    dimensions: Optional[int] = Field(default=None, description="Desired embedding dimensions")
    max_length: Optional[int] = Field(default=DEFAULT_MAX_TEXT_LENGTH, description="Max text length before splitting")
    truncate: bool = Field(default=True, description="Truncate long texts")
    batch_size: int = Field(default=32, ge=1, le=256, description="Batch size for processing")


# Load the configured model
try:
    model_name = config["model"]["name"]
    trust_remote_code = config["model"]["trust_remote_code"]
    model = SentenceTransformer(
        model_name, trust_remote_code=trust_remote_code)

    # Get model info
    model_info = config["models_info"].get(model_name, {})
    model_dimensions = model_info.get("dimensions", 384)
    supports_task = model_info.get("supports_task", False)

    logger.info(
        f"Model {model_name} loaded successfully with {model_dimensions} dimensions")
except Exception as e:
    logger.error(f"Failed to load model: {e}")
    raise


@app.post("/embed")
async def generate_embeddings(request: EmbeddingRequest):
    try:
        texts = request.texts
        task = request.task
        dimensions = request.dimensions or model_dimensions
        max_length = request.max_length
        truncate = request.truncate
        batch_size = request.batch_size

        if not texts:
            raise HTTPException(status_code=400, detail="No texts provided")

        # Предобработка текстов для длинных документов
        processed_texts = []
        for i, text in enumerate(texts):
            if max_length and len(text) > max_length:
                if truncate:
                    # Обрезаем с предупреждением
                    logger.warning(
                        f"Text {i} truncated from {len(text)} to {max_length} characters"
                    )
                    processed_texts.append(text[:max_length])
                else:
                    # Разбиваем на части
                    chunks = split_long_text(text, max_length)
                    processed_texts.extend(chunks)
            else:
                processed_texts.append(text)

        # Используем torch.no_grad() для экономии памяти
        all_embeddings = []
        
        with torch.no_grad():
            # Обрабатываем батчами для больших объёмов
            for i in range(0, len(processed_texts), batch_size):
                batch_texts = processed_texts[i:i + batch_size]
                logger.debug(
                    f"Processing batch {i//batch_size + 1}/"
                    f"{(len(processed_texts) + batch_size - 1)//batch_size}"
                )
                
                # Generate embeddings with different parameters based on model capabilities
                if supports_task:
                    batch_embeddings = model.encode(
                        batch_texts,
                        task=task,
                        prompt_name=task,
                        normalize_embeddings=True,
                        output_value="sentence_embedding",
                        precision="float32",
                        convert_to_numpy=True
                    )
                else:
                    # For models that don't support task parameter
                    batch_embeddings = model.encode(
                        batch_texts,
                        normalize_embeddings=True,
                        convert_to_numpy=True,
                        show_progress_bar=len(processed_texts) > batch_size
                    )
                
                # Конвертируем numpy array в список и добавляем
                if hasattr(batch_embeddings, 'tolist'):
                    all_embeddings.extend(batch_embeddings.tolist())
                else:
                    all_embeddings.extend(batch_embeddings)

        # Если тексты разбивались, объединяем эмбеддинги (усредняем)
        if len(processed_texts) > len(texts):
            all_embeddings = merge_split_embeddings(
                all_embeddings, texts, max_length
            )

        # Convert embeddings to list for JSON serialization
        # all_embeddings уже список, проверяем нужно ли конвертировать
        if hasattr(all_embeddings, 'tolist'):
            embeddings_list = all_embeddings.tolist()
        else:
            embeddings_list = all_embeddings

        # Проверка консистентности размерности эмбеддингов
        if embeddings_list:
            dimensions = len(embeddings_list[0])
            for i, emb in enumerate(embeddings_list):
                if len(emb) != dimensions:
                    raise ValueError(
                        f"Inconsistent embedding dimensions at index {i}: "
                        f"expected {dimensions}, got {len(emb)}"
                    )
        else:
            dimensions = 0

        return {
            "embeddings": embeddings_list,
            "dimensions": dimensions,
            "model": model_name,
            "task": task if supports_task else "default",
            "input_texts": texts,
            "processed_count": len(processed_texts),
            "batch_size": batch_size
        }

    except ValueError as e:
        logger.error(f"Invalid input data: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating embeddings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def split_long_text(text: str, max_length: int) -> List[str]:
    """
    Разбивает длинный текст на части с перекрытием

    Args:
        text: Исходный текст
        max_length: Максимальная длина части

    Returns:
        Список частей текста
    """
    if len(text) <= max_length:
        return [text]

    # Перекрытие для сохранения контекста (из конфигурации)
    overlap = int(max_length * TEXT_OVERLAP_RATIO)
    chunks = []
    
    start = 0
    while start < len(text):
        end = start + max_length
        
        # Если это не последняя часть, ищем точку разрыва
        if end < len(text):
            # Ищем ближайший newline или точку
            break_point = max(
                text.rfind('\n', start, end),
                text.rfind('. ', start, end),
                text.rfind('.\n', start, end)
            )
            if break_point > start:
                end = break_point + 1
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end - overlap
    
    return chunks


def merge_split_embeddings(
    embeddings: List,
    original_texts: List[str],
    max_length: int
) -> 'torch.Tensor':
    """
    Объединяет эмбеддинги разбитых текстов через усреднение
    
    Args:
        embeddings: Список эмбеддингов
        original_texts: Исходные тексты
        max_length: Максимальная длина
    
    Returns:
        Tensor с объединёнными эмбеддингами
    """
    import numpy as np
    
    # Определяем какие тексты были разбиты
    split_counts = []
    for text in original_texts:
        if len(text) <= max_length:
            split_counts.append(1)
        else:
            # Приблизительно оцениваем количество частей
            count = (len(text) + max_length * 0.9 - 1) // (max_length * 0.9)
            split_counts.append(max(1, int(count)))
    
    # Усредняем эмбеддинги для разбитых текстов
    merged = []
    idx = 0
    for count in split_counts:
        if count == 1:
            merged.append(embeddings[idx])
            idx += 1
        else:
            # Усредняем векторы
            chunk_embeddings = np.array(embeddings[idx:idx + count])
            avg_embedding = chunk_embeddings.mean(axis=0)
            merged.append(avg_embedding)
            idx += count
    
    return torch.tensor(merged, dtype=torch.float32)


@app.get("/health")
async def health_check():
    """Health check endpoint for service monitoring"""
    return {
        "status": "healthy",
        "service": "embedding_service",
        "model": model_name
    }


@app.get("/model-info")
async def get_model_info():
    """Get information about the currently loaded model"""
    return {
        "model_name": model_name,
        "dimensions": model_dimensions,
        "supports_task": supports_task,
        "available_models": list(config["models_info"].keys())
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5000)

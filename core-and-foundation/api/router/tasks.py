from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from api.dependencies import get_current_user
from hooks.http_errors import NotFoundError, ValidationError, ConflictError
from utils.auth_models import User
from mongo.collections.tasks import TasksCollection
from mongo.collections.checklist_items import ChecklistItemsCollection
from mongo.collections.comments import CommentsCollection
from mongo.collections.columns import ColumnsCollection

router = APIRouter(prefix="/api/v1", tags=["Tasks"])

# =========================
# 1. Tạo task mới trong một cột
# =========================
@router.post("/columns/{column_id}/tasks", status_code=201)
async def create_task(column_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    column = await ColumnsCollection.get_by_id(column_id)
    if not column:
        raise NotFoundError("Column not found")

    new_task = await TasksCollection.create({
        "columnId": column_id,
        "title": payload.get("title"),
        "description": payload.get("description", ""),
        "dueDate": payload.get("dueDate"),
        "position": await TasksCollection.get_next_position(column_id),
        "assignees": [],
        "labels": [],
        "checklist": [],
        "comments": [],
        "createdBy": current_user.id,
    })

    return new_task


# =========================
# 2. Lấy chi tiết task
# =========================
@router.get("/tasks/{task_id}")
async def get_task(task_id: str, current_user: User = Depends(get_current_user)):
    task = await TasksCollection.get_by_id(task_id)
    if not task:
        raise NotFoundError("Task not found")
    return task


# =========================
# 3. Cập nhật task
# =========================
@router.patch("/tasks/{task_id}")
async def update_task(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    updated = await TasksCollection.update(task_id, payload)
    if not updated:
        raise NotFoundError("Task not found")
    return updated


# =========================
# 4. Move task (Drag & Drop)
# =========================
@router.patch("/tasks/{task_id}/move")
async def move_task(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    updated = await TasksCollection.move(task_id, payload)
    return updated


# =========================
# 5. Xoá task
# =========================
@router.delete("/tasks/{task_id}")
async def delete_task(task_id: str, current_user: User = Depends(get_current_user)):
    await TasksCollection.delete(task_id)
    return {"message": "Deleted"}


# =========================
# 6. Thêm assignee
# =========================
@router.post("/tasks/{task_id}/assignees")
async def add_assignee(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    updated = await TasksCollection.push_item(task_id, "assignees", payload["userId"])
    return updated


# =========================
# 7. Xoá assignee
# =========================
@router.delete("/tasks/{task_id}/assignees/{user_id}")
async def remove_assignee(task_id: str, user_id: str, current_user: User = Depends(get_current_user)):
    updated = await TasksCollection.pull_item(task_id, "assignees", user_id)
    return updated


# =========================
# 8. Thêm label
# =========================
@router.post("/tasks/{task_id}/labels")
async def add_label(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    updated = await TasksCollection.push_item(task_id, "labels", payload["labelId"])
    return updated


# =========================
# 9. Thêm comment
# =========================
@router.post("/tasks/{task_id}/comments")
async def add_comment(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    comment = await CommentsCollection.create({
        "taskId": task_id,
        "content": payload["content"],
        "authorId": current_user.id,
    })
    await TasksCollection.push_item(task_id, "comments", comment["_id"])
    return comment


# =========================
# 10. Thêm checklist item
# =========================
@router.post("/tasks/{task_id}/checklist-items")
async def add_checklist_item(task_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    item = await ChecklistItemsCollection.create({
        "taskId": task_id,
        "text": payload.get("text", ""),
        "completed": False,
    })
    await TasksCollection.push_item(task_id, "checklist", item["_id"])
    return item


# =========================
# 11. Update checklist item
# =========================
@router.patch("/checklist-items/{item_id}")
async def update_checklist_item(item_id: str, payload: dict, current_user: User = Depends(get_current_user)):
    updated = await ChecklistItemsCollection.update(item_id, payload)
    return updated


# =========================
# 12. My Tasks
# =========================
@router.get("/me/tasks")
async def my_tasks(projectId: str | None = None, label: str | None = None, overdue: bool | None = None, current_user: User = Depends(get_current_user)):
    filters = {
        "assignees": current_user.id
    }

    if projectId:
        filters["projectId"] = projectId
    if label:
        filters["labels"] = label
    if overdue:
        filters["dueDate"] = {"$lt": datetime.utcnow()}

    tasks = await TasksCollection.find(filters)
    return tasks

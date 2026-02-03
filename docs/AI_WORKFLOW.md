# AI Workflow — Система Фіксації Дій

**Призначення**: Після кожної завершеної дії фіксувати прогрес в ОБОХ місцях:
1. Artifact `task.md` (AI memory між сесіями)
2. Git `docs/PROGRESS.md` (user-facing tracking)

---

## 📋 Workflow для AI

### Коли фіксувати?
- ✅ Після завершення будь-якої задачі
- ✅ Після підтвердження користувачем
- ✅ Перед notify_user (якщо це кінець роботи)

### Що робити?

#### 1. Оновити Artifact task.md
```
Файл: C:\Users\TRS\.gemini\antigravity\brain\<conversation-id>\task.md

Змінити статус задачі:
- [ ] Task → [x] Task
```

#### 2. Оновити Git docs/PROGRESS.md
```
Файл: d:\dev\eme-telegram-bot\docs\PROGRESS.md

Перемістити задачу:
В процесі 🔄 → Зроблено ✅
```

#### 3. Зробити Git commit
```bash
cd d:\dev\eme-telegram-bot
git add docs/PROGRESS.md
git commit -m "docs: update progress - <опис що зроблено>"
```

---

## 🔄 Template для Синхронізації

### Typical Flow:

```python
# 1. Complete task
# 2. Update artifact task.md
replace_file_content(
    TargetFile="C:\\Users\\TRS\\.gemini\\antigravity\\brain\\<id>\\task.md",
    # ... mark as [x]
)

# 3. Update Git PROGRESS.md
replace_file_content(
    TargetFile="d:\\dev\\eme-telegram-bot\\docs\\PROGRESS.md",
    # ... move to "Зроблено ✅"
)

# 4. Git commit
run_command(
    CommandLine="git add docs/PROGRESS.md && git commit -m 'docs: update progress'",
    Cwd="d:\\dev\\eme-telegram-bot"
)
```

---

## 📊 Checklist перед notify_user

- [ ] Artifact task.md оновлено?
- [ ] Git PROGRESS.md оновлено?
- [ ] Git commit зроблено?
- [ ] Зміни синхронізовані?

---

## 🎯 Приклад Повного Циклу

### Scenario: Completed "Create implementation plan"

```
Step 1: Update artifact
-------
File: task.md
Change: 
- [ ] Create implementation plan 
→ [x] Create implementation plan

Step 2: Update Git tracking
-------
File: docs/PROGRESS.md
Change:
#### В процесі 🔄
- [ ] Create implementation plan

→

#### Зроблено ✅
- [x] Create implementation plan
  - Created 4-phase development plan
  - MVP-first approach
  - Technical stack for each phase

Step 3: Git commit
-------
git commit -m "docs: mark implementation plan as complete"

Step 4: Verify sync
-------
artifact task.md: [x]
Git PROGRESS.md: [x]
Git committed: ✓
```

---

## ⚠️ Critical Rules

1. **NEVER skip Git commit** якщо змінили PROGRESS.md
2. **ALWAYS sync both** - artifact і Git
3. **Git commit message format**: `docs: update progress - <what>`
4. **Check conversation-id** для правильного artifact path

---

## 🔍 Recovery Scenario

Якщо щось не синхронізувалось:

### Знайти conversation ID:
```
artifact path = C:\Users\TRS\.gemini\antigravity\brain\<conversation-id>\
Поточна: a7ef55ee-b828-451e-8982-6b702d2a519c
```

### Перевірити стан:
```bash
# Artifact
cat C:\Users\TRS\.gemini\antigravity\brain\a7ef55ee-b828-451e-8982-6b702d2a519c\task.md

# Git
cat d:\dev\eme-telegram-bot\docs\PROGRESS.md

# Git status
cd d:\dev\eme-telegram-bot && git status
```

### Синхронізувати вручну:
```bash
# Якщо є uncommitted зміни
git add docs/PROGRESS.md
git commit -m "docs: sync progress tracking"
```

---

## 📝 Notes для AI

- Conversation ID може змінитись при новій сесії
- Використовувати `<conversation-id>` placeholder в інструкціях
- Artifact path завжди absolute
- Git path теж absolute (`d:\dev\eme-telegram-bot`)

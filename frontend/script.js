
// ============================================================
// Media Collection Manager - 前端 JavaScript
// ============================================================


// ============================================================
// 1. 基本設定與 HTML 元素
// ============================================================

const API_URL = "/collections";

// JWT 暫時存在記憶體中
// 重新整理網頁後需要再次登入，已改
// 從目前分頁的 sessionStorage 恢復 JWT
let accessToken = sessionStorage.getItem("access_token");

// 目前登入的會員
let currentUser = null;

// 提示訊息計時器
let messageTimer = null;

// 會員相關元素
const authSection = document.getElementById("auth-section");
const memberContent = document.getElementById("member-content");
const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const logoutButton = document.getElementById("logout-button");
const welcomeMessage = document.getElementById("welcome-message");
const authMessage = document.getElementById("auth-message");

// 收藏相關元素
const collectionList = document.getElementById("collection-list");
const addForm = document.getElementById("add-form");
const searchButton = document.getElementById("search-button");
const clearButton = document.getElementById("clear-filters");
const ratingFilters = document.getElementById("rating-filters");

const resultCount = document.getElementById("result-count");
const statusMessage = document.getElementById("status-message");

// 分類中文名稱
const categoryNames = {
    anime: "動漫",
    movie: "電影",
    game: "遊戲"
};



// ============================================================
// Lesson 32：分頁設定
// ============================================================

// 目前位於第幾頁
let currentPage = 1;

// 每頁要顯示幾筆收藏
const PAGE_SIZE = 10;

// 是否還有下一頁
let hasNextPage = false;

// 取得分頁 HTML 元素
const prevPageButton = document.getElementById(
    "prev-page-button"
);

const nextPageButton = document.getElementById(
    "next-page-button"
);

const pageInfo = document.getElementById(
    "page-info"
);


// ============================================================
// 2. 顯示操作提示
// ============================================================

function showMessage(message, type = "success") {

    // 避免前一個計時器提前清除新訊息
    if (messageTimer !== null) {
        clearTimeout(messageTimer);
    }

    statusMessage.textContent = message;
    statusMessage.className = type;

    // 三秒後自動消失
    messageTimer = setTimeout(function () {
        statusMessage.textContent = "";
        statusMessage.className = "";
        messageTimer = null;
    }, 3000);
}


// ============================================================
// 3. 切換登入 / 收藏畫面
// ============================================================

function showLoggedInView() {

    authSection.hidden = true;
    memberContent.hidden = false;

    welcomeMessage.textContent =
        `歡迎回來，${currentUser.username}！`;
}


function showLoggedOutView() {

    authSection.hidden = false;
    memberContent.hidden = true;

    welcomeMessage.textContent = "";

    // 清除原本收藏，避免切換帳號時顯示舊畫面
    collectionList.replaceChildren();

    resultCount.textContent = "找到 0 筆作品";

    for (const id of [
        "total-count",
        "anime-count",
        "movie-count",
        "game-count"
    ]) {
        document.getElementById(id).textContent = "—";
    }
}


// ============================================================
// 4. 登出
// ============================================================


function logout(showNotice = true) {

    // 清除 JavaScript 記憶體中的 JWT
    accessToken = null;
    currentUser = null;



    // 同時刪除 sessionStorage 中的 JWT
    sessionStorage.removeItem("access_token");

    // 回到登入畫面
    showLoggedOutView();

    if (showNotice) {
        authMessage.textContent = "已登出，請重新登入。";
    }
}



// ============================================================
// 5. 共用 API 請求函式
// ============================================================

async function apiFetch(url, options = {}) {

    // 合併原本的 HTTP Headers
    const headers = new Headers(options.headers || {});

    // 已登入時，自動附上 JWT
    if (accessToken !== null) {
        headers.set(
            "Authorization",
            `Bearer ${accessToken}`
        );
    }

    const response = await fetch(url, {
        ...options,
        headers: headers
    });

    // 會員 API 若出現 401，表示 Token 無效或過期
    if (response.status === 401 && accessToken !== null) {
        logout(false);

        authMessage.textContent =
            "登入已過期，請重新登入。";
    }

    return response;
}


// ============================================================
// 6. 會員註冊
// ============================================================

registerForm.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        const username = document.getElementById(
            "register-username"
        ).value.trim();

        const password = document.getElementById(
            "register-password"
        ).value;

        try {

            const response = await fetch("/users/register", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    username: username,
                    password: password
                })
            });

            if (response.status === 409) {
                authMessage.textContent = "這個帳號已經存在！";
                return;
            }

            if (!response.ok) {
                authMessage.textContent =
                    "註冊失敗，請檢查帳號和密碼格式。";
                return;
            }

            authMessage.textContent =
                "註冊成功！請使用新帳號登入。";

            registerForm.reset();

        } catch (error) {
            console.error(error);
            authMessage.textContent = "無法連接伺服器。";
        }
    }
);


// ============================================================
// 7. 會員登入
// ============================================================

loginForm.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        const username = document.getElementById(
            "login-username"
        ).value.trim();

        const password = document.getElementById(
            "login-password"
        ).value;

        try {

            // 先用帳號和密碼取得 JWT
            const response = await fetch("/users/login", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    username: username,
                    password: password
                })
            });

            if (response.status === 401) {

                // 讀取 FastAPI 回傳的錯誤內容
                const errorData = await response.json();

                // 顯示後端提供的錯誤原因
                authMessage.textContent =
                    errorData.detail || "登入失敗";

                return;
            }

            if (!response.ok) {
                authMessage.textContent = "登入失敗。";
                return;
            }

            const tokenData = await response.json();

            // 儲存 JWT 到目前分頁的 sessionStorage
            accessToken = tokenData.access_token;

            sessionStorage.setItem(
                "access_token",
                accessToken
            );

            // 使用 JWT 查詢真正登入的會員
            const userResponse = await apiFetch("/users/me");

            if (!userResponse.ok) {
                throw new Error("無法取得會員資料");
            }

            currentUser = await userResponse.json();

            // 顯示會員專屬畫面
            authMessage.textContent = "";
            showLoggedInView();

            // 清除表單中的密碼
            loginForm.reset();

            // 讀取個人收藏及統計資料
            await Promise.all([
                loadCollections(),
                loadStatistics()
            ]);

        } catch (error) {
            console.error(error);

            accessToken = null;
            currentUser = null;

            sessionStorage.removeItem("access_token");

            showLoggedOutView();

            authMessage.textContent =
                "登入失敗，請確認伺服器是否正常運作。";
        }
    }
);


// ============================================================
// 密碼顯示 / 隱藏
// ============================================================

// 找到所有密碼小眼睛按鈕
const passwordToggleButtons = document.querySelectorAll(
    ".password-toggle"
);

for (const button of passwordToggleButtons) {

    button.addEventListener("click", function () {

        // 取得要控制的密碼欄位 ID
        const targetId = button.dataset.target;

        const passwordInput = document.getElementById(
            targetId
        );

        // 判斷目前是否隱藏密碼
        const isHidden = passwordInput.type === "password";

        // 在 password 與 text 之間切換
        passwordInput.type = isHidden
            ? "text"
            : "password";

        // 更新小眼睛圖示
        button.textContent = isHidden ? "🙈" : "👁";

        // 更新無障礙說明
        button.setAttribute(
            "aria-label",
            isHidden ? "隱藏密碼" : "顯示密碼"
        );

        button.setAttribute(
            "aria-pressed",
            String(isHidden)
        );
    });
}




// ============================================================
// 8. 登出按鈕
// ============================================================

logoutButton.addEventListener("click", function () {
    logout();
});


//搜尋條件改變時，回到第一頁
async function resetPaginationAndLoad() {
    currentPage = 1;
    hasNextPage = false;

    updatePagination();

    await loadCollections();
}

// ============================================================
// 9. 動態產生 1～10 分的篩選選項
// ============================================================

function createRatingFilters() {

    for (let rating = 1; rating <= 10; rating++) {

        const label = document.createElement("label");

        const checkbox = document.createElement("input");

        checkbox.type = "checkbox";
        checkbox.name = "filter-rating";
        checkbox.value = String(rating);

        label.appendChild(checkbox);
        label.append(` ${rating} 分`);

        ratingFilters.appendChild(label);
    }
}


// ============================================================
// 10. 建立搜尋網址
// ============================================================

function buildSearchURL() {

    const params = new URLSearchParams();

    const title = document.getElementById(
        "search-title"
    ).value.trim();

    if (title !== "") {
        params.append("title", title);
    }

    // 多選分類
    const selectedCategories = document.querySelectorAll(
        'input[name="filter-category"]:checked'
    );

    for (const checkbox of selectedCategories) {
        params.append("category", checkbox.value);
    }

    // 多選評分
    const selectedRatings = document.querySelectorAll(
        'input[name="filter-rating"]:checked'
    );

    for (const checkbox of selectedRatings) {
        params.append("rating", checkbox.value);
    }

    // 排序
    params.append(
        "sort_by",
        document.getElementById("sort-by").value
    );

    params.append(
        "order",
        document.getElementById("sort-order").value
    );

    return `${API_URL}?${params.toString()}`;
}


// ============================================================
// 11. GET：讀取目前會員的收藏
// ============================================================

async function loadCollections() {

    if (accessToken === null) return;

    collectionList.textContent = "載入收藏中...";

    try {

        // 取得原本包含搜尋、分類、評分、排序的網址
        const url = new URL(
            buildSearchURL(),
            window.location.origin
        );

        // 加入分頁參數
        url.searchParams.set("page", currentPage);
        url.searchParams.set("page_size", PAGE_SIZE);

        // 發送帶有 JWT 的收藏請求
        const response = await apiFetch(url.toString());

        if (!response.ok) {
            throw new Error("讀取收藏失敗");
        }

        
        // 取得後端回傳的收藏資料
        const allRows = await response.json();

        // 登出或 Token 過期後，不再顯示資料
        if (accessToken === null) return;

        // 後端多查一筆，判斷是否還有下一頁
        hasNextPage = allRows.length > PAGE_SIZE;

        // 只取出目前這一頁要顯示的收藏
        const collections = allRows.slice(0, PAGE_SIZE);

        // 顯示收藏清單
        displayCollections(collections);

        // 更新上一頁、下一頁按鈕
        updatePagination();

        // 更新作品數量文字
        resultCount.textContent =
            `第 ${currentPage} 頁，共顯示 ${collections.length} 筆作品`;


    } catch (error) {

        console.error(error);

        if (accessToken !== null) {
            collectionList.textContent = "無法讀取收藏資料";
        }
    }
}



// ============================================================
// Lesson 31：下載會員收藏 CSV
// ============================================================

const exportCsvButton = document.getElementById(
    "export-csv-button"
);

exportCsvButton.addEventListener("click", async () => {

    try {

        // 使用 apiFetch，自動附加 JWT
        const response = await apiFetch(
            "/collections/export/csv"
        );

        if (!response.ok) {
            throw new Error("匯出收藏失敗");
        }

        // 將後端回傳的檔案轉成 Blob
        const blob = await response.blob();

        // 產生暫時的下載網址
        const url = URL.createObjectURL(blob);

        // 建立暫時的下載連結
        const link = document.createElement("a");

        link.href = url;
        link.download = "my_collections.csv";

        // 觸發下載
        document.body.appendChild(link);
        link.click();

        // 清除暫時連結及網址
        link.remove();
        URL.revokeObjectURL(url);

        showMessage("收藏清單匯出成功！");

    } catch (error) {

        console.error(error);

        showMessage("匯出失敗，請稍後再試", "error");
    }
});





// ============================================================
// 12. 顯示收藏卡片
// ============================================================

function displayCollections(collections) {

    collectionList.replaceChildren();

    resultCount.textContent =
        `找到 ${collections.length} 筆作品`;

    if (collections.length === 0) {
        collectionList.textContent =
            "目前沒有符合條件的收藏。";
        return;
    }

    collections.forEach((collection, index) => {

        const card = document.createElement("div");
        card.className = "collection-card";

        const title = document.createElement("h3");
        title.textContent = collection.title;

        const category = document.createElement("span");
        category.className = "collection-category";
        category.textContent =
            categoryNames[collection.category];

        const rating = document.createElement("p");
        rating.className = "collection-rating";
        rating.textContent =
            `★ ${collection.rating}/10`;

        // 前端顯示連續編號
        //const number = document.createElement("p");
        //number.textContent = `編號：${index + 1}`;

        // 編輯按鈕
        const editButton = document.createElement("button");
        editButton.textContent = "編輯";

        editButton.addEventListener("click", function () {
            createEditForm(collection, card);
        });

        // 刪除按鈕
        const deleteButton = document.createElement("button");
        deleteButton.textContent = "刪除";
        deleteButton.className = "delete-button";

        deleteButton.addEventListener("click", function () {
            deleteCollection(collection.id, collection.title);
        });

        card.appendChild(title);
        card.appendChild(category);
        card.appendChild(rating);
        //card.appendChild(number);  //顯示編號(已取消)
        card.appendChild(editButton);
        card.appendChild(deleteButton);

        collectionList.appendChild(card);
    });
}



// ============================================================
// Lesson 32：更新分頁按鈕
// ============================================================

function updatePagination() {

    // 更新目前頁數
    pageInfo.textContent = `第 ${currentPage} 頁`;

    // 第一頁不能再往前
    prevPageButton.disabled = currentPage <= 1;

    // 最後一頁不能再往後
    nextPageButton.disabled = !hasNextPage;
}


// 點擊上一頁
prevPageButton.addEventListener("click", async () => {

    if (currentPage <= 1) {
        return;
    }

    currentPage--;

    await loadCollections();
});


// 點擊下一頁
nextPageButton.addEventListener("click", async () => {

    if (!hasNextPage) {
        return;
    }

    currentPage++;

    await loadCollections();
});





// ============================================================
// 13. POST：新增個人收藏
// ============================================================

addForm.addEventListener(
    "submit",
    async function (event) {

        event.preventDefault();

        const title = document.getElementById(
            "title"
        ).value.trim();

        const category = document.getElementById(
            "category"
        ).value;

        const rating = Number(
            document.getElementById("rating").value
        );

        if (title === "") {
            showMessage("請輸入作品名稱", "error");
            return;
        }

        try {

            const response = await apiFetch(API_URL, {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    title,
                    category,
                    rating
                })
            });

            if (response.status === 401) return;

            if (response.status === 409) {
                showMessage("這部作品已經收藏過了！", "error");
                return;
            }

            if (!response.ok) {
                throw new Error("新增收藏失敗");
            }

            showMessage("新增收藏成功！");
            addForm.reset();

            await Promise.all([
                loadCollections(),
                loadStatistics()
            ]);

        } catch (error) {
            console.error(error);

            if (accessToken !== null) {
                showMessage("新增收藏失敗", "error");
            }
        }
    }
);


// ============================================================
// 14. PUT：更新個人收藏
// ============================================================

async function updateCollection(id, updatedData) {

    try {

        const response = await apiFetch(
            `${API_URL}/${id}`,
            {
                method: "PUT",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(updatedData)
            }
        );

        if (response.status === 401) return false;

        if (response.status === 409) {
            showMessage("同分類已有相同名稱的作品！", "error");
            return false;
        }

        if (response.status === 404) {
            showMessage("找不到這筆收藏。", "error");
            return false;
        }

        if (!response.ok) {
            throw new Error("修改收藏失敗");
        }

        await Promise.all([
            loadCollections(),
            loadStatistics()
        ]);

        showMessage("收藏修改成功！");

        return true;

    } catch (error) {
        console.error(error);

        if (accessToken !== null) {
            showMessage("修改收藏失敗", "error");
        }

        return false;
    }
}


// ============================================================
// 15. 建立卡片內的編輯表單
// ============================================================

function createEditForm(collection, card) {

    card.replaceChildren();

    const form = document.createElement("form");
    form.className = "edit-form";

    // 名稱
    const titleLabel = document.createElement("label");
    titleLabel.textContent = "作品名稱";

    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.value = collection.title;
    titleInput.required = true;

    // 分類
    const categoryLabel = document.createElement("label");
    categoryLabel.textContent = "作品分類";

    const categorySelect = document.createElement("select");

    const categories = [
        { value: "anime", label: "動漫" },
        { value: "movie", label: "電影" },
        { value: "game", label: "遊戲" }
    ];

    for (const category of categories) {

        const option = document.createElement("option");

        option.value = category.value;
        option.textContent = category.label;

        categorySelect.appendChild(option);
    }

    categorySelect.value = collection.category;

    // 評分
    const ratingLabel = document.createElement("label");
    ratingLabel.textContent = "作品評分";

    const ratingSelect = document.createElement("select");

    for (let rating = 1; rating <= 10; rating++) {

        const option = document.createElement("option");

        option.value = String(rating);
        option.textContent = `${rating} 分`;

        ratingSelect.appendChild(option);
    }

    ratingSelect.value = String(collection.rating);

    // 儲存
    const saveButton = document.createElement("button");
    saveButton.type = "submit";
    saveButton.textContent = "儲存修改";

    // 取消
    const cancelButton = document.createElement("button");
    cancelButton.type = "button";
    cancelButton.textContent = "取消";
    cancelButton.className = "cancel-button";

    cancelButton.addEventListener("click", function () {
        loadCollections();
    });

    // 顯示錯誤
    const errorMessage = document.createElement("p");
    errorMessage.className = "edit-error";

    // 提交修改
    form.addEventListener("submit", async function (event) {

        event.preventDefault();

        const title = titleInput.value.trim();

        if (title === "") {
            errorMessage.textContent = "作品名稱不能為空";
            return;
        }

        const updatedData = {
            title,
            category: categorySelect.value,
            rating: Number(ratingSelect.value)
        };

        saveButton.disabled = true;

        try {
            const success = await updateCollection(
                collection.id,
                updatedData
            );

            if (!success && accessToken !== null) {
                errorMessage.textContent =
                    "修改失敗，請查看上方錯誤提示。";
            }

        } finally {
            saveButton.disabled = false;
        }
    });

    form.appendChild(titleLabel);
    form.appendChild(titleInput);

    form.appendChild(categoryLabel);
    form.appendChild(categorySelect);

    form.appendChild(ratingLabel);
    form.appendChild(ratingSelect);

    form.appendChild(saveButton);
    form.appendChild(cancelButton);
    form.appendChild(errorMessage);

    card.appendChild(form);
}


// ============================================================
// 16. DELETE：刪除個人收藏
// ============================================================

async function deleteCollection(id, title) {

    const confirmed = confirm(
        `確定要刪除「${title}」嗎？`
    );

    if (!confirmed) return;

    try {

        const response = await apiFetch(
            `${API_URL}/${id}`,
            { method: "DELETE" }
        );

        if (response.status === 401) return;

        if (response.status === 404) {
            showMessage("找不到這筆收藏。", "error");
            return;
        }

        if (!response.ok) {
            throw new Error("刪除收藏失敗");
        }

        await Promise.all([
            loadCollections(),
            loadStatistics()
        ]);

        showMessage("收藏已成功刪除！");

    } catch (error) {

        console.error(error);

        if (accessToken !== null) {
            showMessage("刪除收藏失敗", "error");
        }
    }
}


// ============================================================
// 17. Dashboard 統計
// ============================================================

async function loadStatistics() {

    if (accessToken === null) return;

    const endpoints = [
        "/collections/count",
        "/collections/anime/count",
        "/collections/movie/count",
        "/collections/game/count"
    ];

    try {

        // 同時取得四項統計
        const responses = await Promise.all(
            endpoints.map(url => apiFetch(url))
        );

        for (const response of responses) {
            if (!response.ok) {
                throw new Error("讀取統計資料失敗");
            }
        }

        const [
            totalData,
            animeData,
            movieData,
            gameData
        ] = await Promise.all(
            responses.map(response => response.json())
        );

        if (accessToken === null) return;

        document.getElementById("total-count").textContent =
            totalData.total;

        document.getElementById("anime-count").textContent =
            animeData.total;

        document.getElementById("movie-count").textContent =
            movieData.total;

        document.getElementById("game-count").textContent =
            gameData.total;

    } catch (error) {

        console.error(error);

        if (accessToken !== null) {
            showMessage("統計資料讀取失敗", "error");
        }
    }
}


// ============================================================
// 18. 搜尋、清除篩選
// ============================================================

// 搜尋
searchButton.addEventListener("click", () => {
    resetPaginationAndLoad();
});

// 清除篩選
clearButton.addEventListener("click", function () {

    document.getElementById("search-title").value = "";

    const checkboxes = document.querySelectorAll(
        'input[name="filter-category"], input[name="filter-rating"]'
    );

    for (const checkbox of checkboxes) {
        checkbox.checked = false;
    }

    document.getElementById("sort-by").value = "id";
    document.getElementById("sort-order").value = "asc";

    loadCollections();
});



// ============================================================
// 20. 重新整理後恢復登入狀態
// ============================================================

async function restoreSession() {

    // 沒有 JWT，不需要恢復登入
    if (accessToken === null) {
        return;
    }

    try {

        // 使用儲存的 JWT 向後端確認會員身分
        const response = await apiFetch("/users/me");

        // Token 無效或過期
        if (!response.ok) {
            logout(false);
            return;
        }

        // 取得目前登入的會員
        currentUser = await response.json();

        // 顯示會員主畫面
        showLoggedInView();

        // 重新載入自己的收藏和統計
        await Promise.all([
            loadCollections(),
            loadStatistics()
        ]);

    } catch (error) {

        console.error(error);

        // 連線失敗時先保持在登入畫面
        // 不直接清除尚未確認過期的 Token
        showLoggedOutView();

        authMessage.textContent =
            "暫時無法恢復登入，請確認伺服器連線。";
    }
}



// ============================================================
// 19. 網頁初始化
// ============================================================

// 建立評分篩選選項
createRatingFilters();

// 預設先隱藏收藏畫面
showLoggedOutView();

// 如果 sessionStorage 有 JWT，就嘗試恢復登入
restoreSession();

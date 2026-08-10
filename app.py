mport streamlit as st
import pandas as pd
import requests
import datetime
import plotly.express as px

# --- НАСТРОЙКИ СТРАНИЦЫ ---
st.set_page_config(page_title="Юнит-экономика Ozon", page_icon="📈 ", layout="wide")

st.title("Дашборд: Юнит-экономика и Маржинальность")
st.markdown("Приложение подключается к API Ozon, анализирует финансовые транзакции и высчитывает чистую маржу по каждому артикулу.")

# --- БОКОВАЯ ПАНЕЛЬ: АВТОРИЗАЦИЯ API ---
st.sidebar.header("🔑  Доступ к Ozon API")
client_id = st.sidebar.text_input("Client ID")
api_key = st.sidebar.text_input("API Key", type="password")

st.sidebar.markdown("---")
date_from = st.sidebar.date_input("Дата начала", datetime.date.today() - datetime.timedelta(days=30))
date_to = st.sidebar.date_input("Дата окончания", datetime.date.today())

# --- ФУНКЦИИ API OZON ---
@st.cache_data(ttl=600)
def fetch_ozon_transactions(client_id, api_key, d_from, d_to):
    """Скачивает транзакции (доходы и расходы) через Ozon API"""
    url = "https://api-seller.ozon.ru/v3/finance/transaction/list"
    headers = {
        "Client-Id": client_id,
        "Api-Key": api_key,
        "Content-Type": "application/json"
    }
    
    # Форматирование дат по стандарту RFC3339 (требование Ozon)
    date_from_str = d_from.strftime("%Y-%m-%dT00:00:00.000Z")
    date_to_str = d_to.strftime("%Y-%m-%dT23:59:59.000Z")
    
    payload = {
        "filter": {
            "date": {
                "from": date_from_str,
                "to": date_to_str
            },
            "operation_type": [],
            "transaction_type": "all"
        },
        "page": 1,
        "page_size": 1000
    }
    
    response = requests.post(url, headers=headers, json=payload)
    if response.status_code == 200:
        return response.json().get("result", {}).get("operations", [])
    else:
        st.error(f"Ошибка API: {response.status_code} - {response.text}")
        return []

# --- ОБРАБОТКА ДАННЫХ И ИНТЕРФЕЙС ---
if st.sidebar.button("Загрузить данные из Ozon"):
    if not client_id or not api_key:
        st.sidebar.error("Введите Client ID и API Key!")
    else:
        with st.spinner("Сбор данных по API..."):
            raw_data = fetch_ozon_transactions(client_id, api_key, date_from, date_to)
            
            if raw_data:
                # Парсинг ответа API в плоскую таблицу
                parsed_data = []
                for op in raw_data:
                    for item in op.get("items", []):
                        parsed_data.append({
                            "Артикул": item.get("name", "Неизвестно"),
                            "SKU": item.get("sku", 0),
                            "Сумма начисления": op.get("amount", 0),
                            "Тип операции": op.get("operation_type_name", "")
                        })
                
                df = pd.DataFrame(parsed_data)
                
                # Фильтрация: выделяем выручку и расходы Ozon
                df["Выручка"] = df.apply(lambda x: x["Сумма начисления"] if x["Сумма начисления"] > 0 else 0, axis=1)
                df["Комиссии и Логистика Ozon"] = df.apply(lambda x: abs(x["Сумма начисления"]) if x["Сумма начисления"] < 0 else 0, axis=1)
                
                # Группировка по артикулам
                unit_econ = df.groupby("Артикул").agg({
                    "Выручка": "sum",
                    "Комиссии и Логистика Ozon": "sum",
                    "SKU": "count" # Количество операций
                }).rename(columns={"SKU": "Кол-во транзакций"}).reset_index()
                
                # Сохраняем в session_state, чтобы таблица не сбрасывалась при вводе себестоимости
                st.session_state['unit_econ'] = unit_econ
                st.success("Данные успешно загружены!")

if 'unit_econ' in st.session_state:
    unit_econ = st.session_state['unit_econ']
    
    st.subheader("Введите себестоимость товаров")
15:19
st.markdown("API Ozon не знает, за сколько вы закупаете товар. Укажите общую себестоимость проданных единиц для каждого артикула, чтобы рассчитать чистую маржу.")
    
    # Редактируемая таблица для ввода себестоимости
    unit_econ["Себестоимость (закупка)"] = 0.0
    edited_df = st.data_editor(
        unit_econ,
        column_config={
            "Себестоимость (закупка)": st.column_config.NumberColumn(
                "Себестоимость (руб)",
                help="Введите общую сумму закупки для проданного объема",
                min_value=0.0,
                step=10.0,
            )
        },
        disabled=["Артикул", "Выручка", "Комиссии и Логистика Ozon", "Кол-во транзакций"],
        hide_index=True,
    )
    
    # --- РАСЧЕТ ЮНИТ-ЭКОНОМИКИ И МАРЖИНАЛЬНОСТИ ---
    # Чистая прибыль = Выручка - Удержания Ozon - Себестоимость
    edited_df["Чистая прибыль"] = edited_df["Выручка"] - edited_df["Комиссии и Логистика Ozon"] - edited_df["Себестоимость (закупка)"]
    
    # Маржинальность = (Чистая прибыль / Выручка) * 100
    edited_df["Маржинальность, %"] = (edited_df["Чистая прибыль"] / edited_df["Выручка"]) * 100
    edited_df["Маржинальность, %"] = edited_df["Маржинальность, %"].fillna(0).round(2)
    
    # Сортировка
    final_df = edited_df.sort_values(by="Маржинальность, %", ascending=False)
    
    st.markdown("---")
    st.subheader("📊  Итоговая маржинальность по товарам")
    
    # Оформление таблицы (цветовая подсветка маржи)
    def color_margin(val):
        if val > 20: color = '#e6ffe6' # Зеленый (Хорошая маржа)
        elif val > 0: color = '#fff5e6' # Желтый (Слабая маржа)
        else: color = '#ffe6e6' # Красный (Убыток)
        return f'background-color: {color}'

    st.dataframe(
        final_df.style.applymap(color_margin, subset=['Маржинальность, %']).format({
            "Выручка": "{:,.2f} ₽",
            "Комиссии и Логистика Ozon": "{:,.2f} ₽",
            "Себестоимость (закупка)": "{:,.2f} ₽",
            "Чистая прибыль": "{:,.2f} ₽",
            "Маржинальность, %": "{:.2f}%"
        }),
        use_container_width=True,
        hide_index=True
    )
    
    # Визуализация
    st.subheader("Визуализация маржинальности")
    fig = px.bar(
        final_df,
        x="Артикул",
        y="Маржинальность, %",
        color="Маржинальность, %",
        color_continuous_scale=[(0, "red"), (0.5, "yellow"), (1, "green")],
        title="Маржинальность товаров (в процентах)"
    )
    st.plotly_chart(fig, use_container_width=True)

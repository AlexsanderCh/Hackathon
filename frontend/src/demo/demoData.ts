// ============================================================================
// ДЕМОНСТРАЦИОННЫЕ ДАННЫЕ (только для проверки интерфейса).
// Эти значения НЕ являются реальным расходом API и НЕ попадают в рабочий режим.
// Реальный расчёт стоимости появится на этапе 3A/3B (usage от провайдера +
// тариф модели + курс ЦБ РФ). Сейчас стоимость НЕ рассчитывается формулой,
// а показана как статический пример с явной маркировкой «ДЕМО».
// ============================================================================

import type { Metric } from '../types';

export const DEMO_FLAG = true; // признак демо-режима

// Показатели под диалогом (Токены / Стоимость / Длительность) — демонстрационные.
export const demoMetrics: Metric[] = [
  { label: 'Токены', value: '18 420', unit: 'tok', demo: true },
  { label: 'Стоимость', value: '0,48', unit: '₽', demo: true },
  { label: 'Длительность', value: '18', unit: 'с', demo: true },
];

// Демонстрационный бюджет токенов (верхняя панель). НЕ реальный расход.
export const demoBudget = {
  spent: '1 240',
  limit: '5 000',
  currency: '₽',
  demo: true,
};

// Демонстрационная детализация стоимости (для модального окна).
// Тарифы, курс и валюта НЕ заданы — честно показываем «не рассчитано».
export const demoCost = {
  provider: 'DeepSeek',
  model: 'DeepSeek-V3',
  inputTokens: 16210,
  outputTokens: 2210,
  cachedTokens: 0,
  tariffInput: null as string | null, // тариф за 1000 входных токенов
  tariffOutput: null as string | null,
  tariffCached: null as string | null,
  currency: null as string | null,
  rateRub: null as number | null,
  rateDate: null as string | null,
  rateSource: null as string | null,
  total: '0,48',
  totalCurrency: '₽',
};

import { defineStore } from 'pinia';
import { fetchActionBindings, fetchRegistries, saveActionBindings, saveRegistries } from '@/services/api';

export type ActionBindingArgs = Record<string, unknown>;

export type ActionBindingItem = {
  id: string | number;
  act_name: string;
  func_name: string;
  handler_type?: string | null;
  act_type?: string | null;
  act_description?: string | null;
  parameters?: unknown[];
  act_args?: ActionBindingArgs;
  act_args_str?: string;
};

export type RegistryItem = {
  id: string | number;
  name: string;
  value: unknown[];
  value_str?: string;
};

type ActionBindingStoreState = {
  actionBindings: ActionBindingItem[];
  registries: RegistryItem[];
  loadedForProject: string | null;
  loadSequence: number;
  loading: boolean;
};

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

function normalizeActionBinding(item: unknown, index: number): ActionBindingItem {
  const raw = asRecord(item);
  const actName = String(raw.act_name ?? '').trim();
  const funcName = String(raw.func_name ?? '').trim();
  const actArgs = asRecord(raw.act_args);
  return {
    id: raw.id != null ? String(raw.id) : `${actName || 'act'}-${index}`,
    act_name: actName,
    func_name: funcName,
    handler_type: raw.handler_type == null ? null : String(raw.handler_type),
    act_type: raw.act_type == null ? null : String(raw.act_type),
    act_description: raw.act_description == null ? null : String(raw.act_description),
    parameters: Array.isArray(raw.parameters) ? raw.parameters : undefined,
    act_args: actArgs,
    act_args_str: JSON.stringify(actArgs, null, 2),
  };
}

function normalizeRegistry(item: unknown, index: number): RegistryItem {
  const raw = asRecord(item);
  const value = Array.isArray(raw.value)
    ? raw.value
    : raw.value == null
      ? []
      : [raw.value];
  return {
    id: raw.id != null ? String(raw.id) : `${String(raw.name ?? 'registry')}-${index}`,
    name: String(raw.name ?? '').trim(),
    value,
    value_str: JSON.stringify(value, null, 2),
  };
}

export const useActionBindingStore = defineStore('action-bindings', {
  state: (): ActionBindingStoreState => ({
    actionBindings: [],
    registries: [],
    loadedForProject: null,
    loadSequence: 0,
    loading: false,
  }),
  getters: {
    actionBindingMap(state): Record<string, ActionBindingItem> {
      const map: Record<string, ActionBindingItem> = {};
      state.actionBindings.forEach((item) => {
        const key = String(item.act_name || '').trim();
        if (key) map[key] = item;
      });
      return map;
    },
    registryTokens(state): string[] {
      return state.registries
        .map((item) => String(item.name || '').trim())
        .filter(Boolean)
        .map((name) => `{${name}}`);
    },
  },
  actions: {
    acceptImport(projectName: string, saved: unknown[]) {
      if (this.loadedForProject !== projectName) return;
      ++this.loadSequence;
      this.loading = false;
      this.actionBindings = saved.map(normalizeActionBinding);
    },

    async load(projectName: string | null, force = false) {
      if (!force && projectName && this.loadedForProject === projectName && !this.loading) return;
      const sequence = ++this.loadSequence;
      if (this.loadedForProject !== projectName || !projectName) {
        this.actionBindings = [];
        this.registries = [];
        this.loadedForProject = null;
        this.loading = false;
      }

      if (!projectName) {
        return;
      }

      this.loading = true;
      try {
        const [actData, regData] = await Promise.all([
          fetchActionBindings(projectName),
          fetchRegistries(projectName),
        ]);
        if (sequence !== this.loadSequence) return;
        this.actionBindings = Array.isArray(actData)
          ? actData.map((item, index) => normalizeActionBinding(item, index))
          : [];
        this.registries = Array.isArray(regData)
          ? regData.map((item, index) => normalizeRegistry(item, index))
          : [];
        this.loadedForProject = projectName;
      } finally {
        if (sequence === this.loadSequence) this.loading = false;
      }
    },

    async saveActionBindingsForProject(projectName: string, rows: ActionBindingItem[]) {
      if (!projectName) return;
      const payload = rows.map((act) => ({
        id: act.id,
        act_name: String(act.act_name || '').trim(),
        func_name: String(act.func_name || '').trim(),
        handler_type: act.handler_type ?? null,
        act_type: act.act_type ?? null,
        act_description: act.act_description ?? null,
        parameters: act.parameters,
        act_args: asRecord(act.act_args),
      }));
      await saveActionBindings(projectName, payload);
      this.acceptImport(projectName, payload);
    },

    async saveRegistriesForProject(projectName: string, rows: RegistryItem[]) {
      if (!projectName) return;
      const payload = rows.map((reg) => ({
        id: reg.id,
        name: String(reg.name || '').trim(),
        value: Array.isArray(reg.value) ? reg.value : [],
      }));
      await saveRegistries(projectName, payload);
      if (projectName === this.loadedForProject) this.registries = payload.map(normalizeRegistry);
    },
  },
});

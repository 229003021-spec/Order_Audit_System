// IndexedDB offline draft queue for Salesman mobile order entry
const DB_NAME = 'factoryflow_offline';
const STORE_NAME = 'pending_orders';
const DB_VERSION = 1;

export interface OfflineOrderDraft {
  localId: string;
  idempotencyKey: string;
  customer_id: number;
  customer_name: string;
  order_date: string;
  notes?: string;
  items: { product_id: number; product_name: string; quantity: string; unit_code: string; unit_price: string }[];
  createdAt: string;
  syncError?: string;
}

function openDB(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: 'localId' });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

export async function saveOfflineOrder(draft: OfflineOrderDraft): Promise<void> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put(draft);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

export async function listOfflineOrders(): Promise<OfflineOrderDraft[]> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => resolve((req.result as OfflineOrderDraft[]) || []);
    req.onerror = () => reject(req.error);
  });
}

export async function removeOfflineOrder(localId: string): Promise<void> {
  const db = await openDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).delete(localId);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
}

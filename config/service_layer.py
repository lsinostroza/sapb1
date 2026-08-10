import os
import threading
import requests
from requests import Session
from dotenv import load_dotenv

load_dotenv()


class ServiceLayerManager:
    """
    Singleton thread-safe para manejar una sesión persistente contra
    SAP B1 Service Layer. Pensado para ser compartido por múltiples
    servicios dentro del mismo proceso Python.

    Reglas de uso para servicios que lo consuman:
    - Preferir siempre `sl_manager.request(...)` en vez de tomar
      `sl_manager.get_session()` y hacer requests manuales. `request()`
      ya maneja el retry automático ante 401/403 de forma segura.
    - Si de todas formas se necesita la sesión "cruda", usar
      `get_session()` (nunca `_login()` directamente, es privado).
    """

    _instance = None
    _lock = threading.Lock()  # protege la creación del singleton

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(ServiceLayerManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        # Guard para que __init__ no reinicialice estado en cada
        # instanciación del singleton (Python igual llama __init__
        # cada vez que se hace ServiceLayerManager()).
        if getattr(self, "_initialized", False):
            return

        self.sl_base = os.getenv("SL_BASE", "").rstrip("/")
        self.sl_user = os.getenv("SL_USER")
        self.sl_pass = os.getenv("SL_PASS")
        self.hana_data = os.getenv("HANA_DATA")

        self._session: Session | None = None
        # Lock exclusivo para operaciones de login/logout/uso de sesión.
        # Serializa el acceso entre servicios que corren en distintos
        # hilos dentro del mismo proceso.
        self._session_lock = threading.RLock()

        self._initialized = True

    # ------------------------------------------------------------------
    # Login / sesión
    # ------------------------------------------------------------------
    def _login(self) -> Session:
        """
        Efectúa el Login en SAP Service Layer y configura una sesión
        nueva. SOLO debe llamarse con `_session_lock` ya adquirido.
        """
        if not all([self.sl_base, self.sl_user, self.sl_pass, self.hana_data]):
            raise RuntimeError(
                "Faltan variables de entorno para Service Layer "
                "(SL_BASE, SL_USER, SL_PASS, HANA_DATA)."
            )

        sess = requests.Session()
        auth_url = f"{self.sl_base}/Login"
        payload = {
            "CompanyDB": self.hana_data,
            "UserName": self.sl_user,
            "Password": self.sl_pass,
        }
        resp = sess.post(auth_url, json=payload, verify=False, timeout=30)

        if resp.status_code != 200:
            raise RuntimeError(
                f"Error de autenticación SL ({resp.status_code}): {resp.text}"
            )

        login_data = resp.json()
        session_id = login_data.get("SessionId")
        if not session_id:
            raise RuntimeError("No se obtuvo SessionId desde Service Layer.")

        # B1SESSION y ROUTEID ya quedan guardadas como cookies en `sess`
        # gracias al Set-Cookie que devuelve el Login (requests.Session
        # las persiste solo). No hace falta duplicarlas como headers;
        # dejamos solo Content-Type/Accept.
        sess.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json",
            }
        )

        print(f"Sesión SL iniciada. SessionId: {session_id[:8]}...")
        self._session = sess
        return self._session

    def get_session(self, force: bool = False) -> Session:
        """
        Obtiene la sesión activa. Si no existe, caducó, o `force=True`,
        la (re)crea. Thread-safe: solo un hilo a la vez puede loguear.
        """
        with self._session_lock:
            if force or self._session is None:
                return self._login()

            # Ping ligero para validar que la sesión sigue activa
            try:
                ping = self._session.get(
                    f"{self.sl_base}/CompanyService_GetAdminInfo",
                    verify=False,
                    timeout=10,
                )
                if ping.status_code in (401, 403):
                    print("Sesión expirada. Renovando autenticación en SL...")
                    return self._login()
            except Exception:
                return self._login()

            return self._session

    def force_relogin(self) -> Session:
        """Punto público para forzar una reconexión (reemplaza a llamar _login() directo)."""
        with self._session_lock:
            return self._login()

    # ------------------------------------------------------------------
    # Helper centralizado con retry automático — úsenlo en vez de
    # `session.post/get(...)` manual en cada servicio.
    # ------------------------------------------------------------------
    def request(self, method: str, path: str, **kwargs):
        """
        Ejecuta una request contra Service Layer usando la sesión activa.
        Si recibe 401/403, fuerza relogin UNA vez y reintenta.
        `path` puede ser relativo (ej: "DeliveryNotes(123)/Close") o
        una URL absoluta.
        """
        url = path if path.startswith("http") else f"{self.sl_base}/{path.lstrip('/')}"
        kwargs.setdefault("verify", False)
        kwargs.setdefault("timeout", 60)

        with self._session_lock:
            session = self.get_session()
            resp = session.request(method, url, **kwargs)

            if resp.status_code in (401, 403):
                print(f"401/403 en {method} {url}. Reautenticando y reintentando...")
                session = self.force_relogin()
                resp = session.request(method, url, **kwargs)

            return resp

    def logout(self):
        with self._session_lock:
            if self._session:
                try:
                    self._session.post(
                        f"{self.sl_base}/Logout", verify=False, timeout=10
                    )
                    self._session.close()
                    print("Sesión de Service Layer cerrada.")
                except Exception as e:
                    print(f"Error al cerrar sesión: {e}")
                finally:
                    self._session = None


# Instancia global exportada
sl_manager = ServiceLayerManager()


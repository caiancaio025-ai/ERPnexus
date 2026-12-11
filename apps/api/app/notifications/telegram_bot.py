"""Rotas de tópicos privados e transporte da Bot API. Não registra o token."""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


def topic_address(link):
    # Link do tópico ou de uma mensagem dentro dele. Nunca visitar o link fornecido.
    match = re.fullmatch(r"https://t\.me/c/([1-9]\d{0,12})/([1-9]\d{0,9})(?:/[1-9]\d{0,9})?/?", link.strip())
    if not match:
        raise ValueError("Cole o link privado do tópico, no formato https://t.me/c/grupo/topico.")
    if match[2] == "1":
        raise ValueError("Escolha um tópico específico do setor, além do Geral.")
    return int("-100" + match[1]), int(match[2])


class TelegramFailure(Exception):
    def __init__(self, status, delay=0):
        self.status = status
        self.delay = delay
        super().__init__(f"Telegram HTTP {status}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def call_bot(token, method, data):
    request = Request(f"https://api.telegram.org/bot{token}/{method}",
                      data=json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=7) as response:
            result = json.load(response)
    except HTTPError as exc:
        delay = 0
        if exc.code == 429:
            try:
                delay = int(json.load(exc).get("parameters", {}).get("retry_after", 0))
            except (OSError, ValueError, TypeError):
                pass
        raise TelegramFailure(exc.code, delay) from None
    except (URLError, OSError, ValueError):
        raise TelegramFailure(503) from None
    if not result.get("ok"):
        raise TelegramFailure(result.get("error_code", 503))
    return result["result"]


def group_message(module, action, title, order_number=None):
    # Os tópicos são visíveis a todo o grupo. Textos livres, valores, notas e
    # informações pessoais continuam sujeitos às permissões dentro do ERP.
    if order_number:
        os_id = str(order_number).removeprefix("OS-")
        if os_id.isdecimal():
            if action == "os_status_changed" and title.startswith(f"OS {os_id} · "):
                return title[:160]
            return f"OS {os_id} · {ACTION_NAMES.get(action, 'Atividade atualizada')}"
    return ACTION_NAMES.get(action, "Nova atividade no setor") + " · Sêntico ERP"


ACTION_NAMES = {
    "os_created": "OS criada", "os_updated": "OS atualizada", "os_inactivated": "OS inativada",
    "analysis_completed": "Análise concluída", "substatus_changed": "Etapa atualizada",
    "quote_created": "Orçamento criado", "quote_updated": "Orçamento atualizado",
    "quote_deleted": "Rascunho excluído", "quote_revision_created": "Nova revisão do orçamento",
    "quote_issued": "Orçamento emitido", "grouped_quote_issued": "Orçamento conjunto emitido",
    "material_requested": "Material solicitado", "material_approved": "Material aprovado",
    "material_purchased": "Material comprado", "material_received": "Material recebido",
    "material_delivered": "Material entregue", "purchase_created": "Pedido de compra registrado",
    "purchase_received": "Compra recebida", "purchase_deleted": "Compra excluída",
    "inventory_receipt": "Entrada no estoque", "inventory_issue": "Saída do estoque",
    "inventory_return": "Devolução ao estoque", "inventory_created": "Item cadastrado",
    "inventory_updated": "Estoque atualizado", "billing": "Faturamento registrado",
    "finance_entry_created": "Lançamento registrado", "finance_entry_updated": "Lançamento atualizado",
    "finance_entry_settled": "Baixa financeira", "finance_entry_deleted": "Lançamento excluído",
    "finance_entry_reopened": "Lançamento reaberto", "finance_exit_invoice_registered": "Nota fiscal registrada",
    "commercial_quote_created": "Orçamento comercial criado", "commercial_quote_updated": "Orçamento comercial atualizado",
    "commercial_quote_issued": "Orçamento comercial emitido", "commercial_quote_status": "Situação do orçamento atualizada",
    "commercial_quote_revised": "Orçamento comercial revisado", "customer_created": "Cliente cadastrado",
    "customer_updated": "Cadastro de cliente atualizado", "employee_created": "Colaborador cadastrado",
    "employee_updated": "Cadastro de colaborador atualizado", "user_created": "Usuário cadastrado",
    "user_updated": "Usuário atualizado", "user_deactivated": "Usuário desativado",
    "painting_created": "Pintura preparada", "painting_sent": "Enviado para pintura",
    "painting_returned": "Retorno da pintura",
}

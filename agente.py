"""Agente reactivo con estado: política explícita sobre el gestor del Avance 2."""
from multimodal import AsistenteMultimodal

class AgenteCultivos(AsistenteMultimodal):
    def estado_publico(self):
        return {"captura": self.base.estado,
                "esperando_imagen": self.esperando_imagen,
                "confirmacion_visual": self.visual_pendiente is not None,
                "confirmacion_intencion": self.pendiente is not None,
                "muestra": self.ids_cortos.get(self.muestra_id),
                "cerrado": self.base.cerrado}

    def regla_activa(self):
        if self.visual_pendiente is not None: return "confirmar_asociacion_visual"
        if self.esperando_imagen: return "esperar_archivo_o_cancelacion"
        if self.pendiente is not None: return "confirmar_intencion"
        if self.flujo_imagen and self.base.estado == "confirmar_guardado": return "revisar_identificacion"
        if self.base.estado not in {"inicio", "menu"}: return "capturar_campo"
        return "interpretar_solicitud"

    def responder(self, texto):
        regla = self.regla_activa()
        antes = self.estado_publico()
        respuesta = super().responder(texto)
        self.evento("decision_agente", regla=regla, antes=antes, despues=self.estado_publico())
        return respuesta

    def recibir_imagen(self, ruta):
        respuesta = super().recibir_imagen(ruta)
        self.evento("decision_agente", regla="clasificar_y_pedir_confirmacion", despues=self.estado_publico())
        return respuesta

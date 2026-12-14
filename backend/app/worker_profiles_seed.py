"""Perfiles completos sin resumir extraídos de Contexto/Datos de los trabajadoresv2.pdf."""
from __future__ import annotations

from typing import Any
from app.lct import norm

# Clave: texto normalizado del nombre en planilla (o variante) -> perfil completo del PDF
WORKER_PROFILES_PDF: dict[str, dict[str, Any]] = {
    "hernan churravin": {
        "nombre_oficial": "Hernán Horacio Churravin",
        "puesto_ficha": "Encargado de carnicería",
        "areas_funcionales": "Carnicería, Abastecimiento, Supervisión",
        "experiencia_previa": "",
        "actividades_responsabilidades": [
            "Realizar pedidos de carne.",
            "Realizar pedidos de pollo.",
            "Realizar pedidos de achuras.",
            "Realizar pedidos de embutidos.",
            "Realizar pedidos de artículos de limpieza.",
            "Realizar pedidos de insumos.",
            "Realizar el armado del mostrador de carnicería.",
            "Organizar las actividades de trabajo del sector.",
            "Atender al público.",
            "Brindar soluciones a los clientes.",
            "Recibir la mercadería.",
            "Registrar la mercadería que ingresa al establecimiento.",
            "Registrar la mercadería que sale del establecimiento.",
            "Supervisar la atención brindada al público.",
            "Verificar que el establecimiento se encuentre limpio y ordenado.",
            "Verificar que los compañeros mantengan una presentación adecuada.",
            "Verificar la disponibilidad de mercadería.",
            "Procurar que los clientes se retiren conformes.",
            "Estar atento a las ofertas semanales.",
            "Supervisar la correcta rotación de mercadería.",
            "Colaborar con el supervisor y el jefe.",
            "Mantener una relación de respeto con los compañeros.",
        ],
        "sugerencias_trabajador": "Manifiesta estar conforme con su trabajo y con las actividades que desempeña actualmente.",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "La ficha manuscrita indica Central, mientras que el Excel indica Entrada. Confirmar nombre completo, equivalencia entre ambos nombres de sucursal y puesto oficial.",
    },
    "gerardo rostan": {
        "nombre_oficial": "Gerardo Nazareno Rostán Burucúa",
        "puesto_ficha": "Atención al público en carnicería",
        "areas_funcionales": "Carnicería, Atención al público, Producción",
        "experiencia_previa": "",
        "actividades_responsabilidades": [
            "Realizar el armado del mostrador de carnicería.",
            "Atender al público en el sector de carnicería.",
            "Preparar pedidos destinados a parrillas.",
            "Preparar pedidos destinados a restaurantes.",
            "Preparar pedidos destinados a countries, barrios privados y otros clientes.",
            "Preparar el milanesado para la elaboración de milanesas variadas.",
            "Recibir mercadería.",
            "Controlar los kilogramos de mercadería recibida.",
            "Controlar el estado de conservación de la mercadería.",
            "Brindar una adecuada atención al público.",
            "Procurar la satisfacción de los clientes respecto a la atención y los productos adquiridos.",
        ],
        "sugerencias_trabajador": "Crecer profesionalmente dentro del puesto que desempeña. Continuar mejorando su desempeño laboral. Superarse progresivamente en sus actividades diarias.",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Ficha de actividades disponible y cotejada.",
    },
    "daniel sosa": {
        "nombre_oficial": "Daniel Alejandro Sosa",
        "puesto_ficha": "Cortador 3 / Operaciones integrales",
        "areas_funcionales": "Carnicería, producción, inventario, logística y administración",
        "experiencia_previa": "",
        "actividades_responsabilidades": [
            "Recepción y abastecimiento: Recibir a los proveedores de carne y de diferentes tipos de productos (carnes, embutidos, pollo).",
            "Controlar calidad, cantidades, peso, temperatura de la mercadería y calidad de las reses.",
            "Verificar sellos, documentación, remitos y trazabilidad de los productos; realizar pedidos de mercadería.",
            "Inventario y almacenamiento: Controlar stock, rotación de productos, fechas de vencimiento, cámaras de carne de las diferentes sucursales y realizar inventarios.",
            "Producción: Realizar desposte y corte de carne, preparar y elaborar productos cárnicos.",
            "Controlar mermas generadas, rendimiento de la materia prima y gestionar el ciclo de la materia prima desde recepción hasta comercialización.",
            "Atención al público y comercialización: Atender clientes, reponer bateas, vender y despachar mercadería.",
            "Limpieza, higiene y calidad: Limpiar mostradores, vidrios, establecimiento y cámaras frigoríficas; controles de calidad, normas bromatológicas y seguridad laboral.",
            "Logística y distribución: Trasladar mercadería entre sucursales, entregar pedidos a clientes, desempeñar funciones de chofer, gestionar pedidos y apoyar traslados de otros establecimientos.",
            "Administración y control económico: Elaborar reportes de vales, realizar balances de mercadería y ganancias, controlar costos de mercadería, administrar actividades básicas del sector y apoyar en otras actividades requeridas.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Aunque figura como Cortador 3, sus actividades incluyen supervisión operativa, administración, logística y control económico. Se recomienda confirmar su nivel de autoridad y sucursales.",
    },
    "enzo ramirez": {
        "nombre_oficial": "Enzo Ramírez",
        "puesto_ficha": "Cortador 4 (pendiente de confirmar ficha)",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Existe una ficha de actividades a nombre de Enzo Candia (Camarista). Debido a la diferencia de apellidos, no se asignaron automáticamente dichas actividades hasta confirmar identidad.",
    },
    "tamara perez": {
        "nombre_oficial": "Tamara Pérez",
        "puesto_ficha": "Cajera",
        "areas_funcionales": "Cajas, Fiambrería, Reposición, Verdulería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [
            "Desempeñar funciones de cajera.",
            "Desempeñar funciones de fiambrera.",
            "Desempeñar funciones de repositora.",
            "Desempeñar funciones de verdulera.",
            "Realizar el control de precios de los productos.",
            "Atender a proveedores.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información confirmada.",
        "observaciones_pdf": "Se requiere mayor detalle sobre funciones en cada sector. No confundir con Tamara Aquino (cronograma de Ruta 26).",
    },
    "lujan arevalo": {
        "nombre_oficial": "Luján Arévalo",
        "puesto_ficha": "Cajera y fiambrera / Administrativa",
        "areas_funcionales": "Administración, Finanzas, Caja, Fiambrería",
        "experiencia_previa": "Franquera de caja y fiambrería (indicado año 2017 en ficha).",
        "actividades_responsabilidades": [
            "Preparar los pagos correspondientes a proveedores de verdura.",
            "Atender el sector de caja cuando sea necesario.",
            "Atender el sector de fiambrería cuando sea necesario.",
            "Elaborar carteles de ofertas de carne y de verdura.",
            "Realizar los retiros de dinero de las cajas y los cierres de caja.",
            "Tomar pedidos destinados al reparto.",
            "Realizar pedidos a proveedores de almacén.",
            "Controlar las cuentas corrientes registradas en el sistema y reclamar pagos pendientes a clientes.",
            "Realizar los pagos semanales a los empleados.",
            "Realizar los pagos mensuales de seguros de vehículos y de los locales.",
            "Cargar facturas y remitos de compra de carne y verdura en Drive.",
            "Registrar cheques y elaborar cheques destinados a proveedores cuando sea necesario.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Sus actividades dependen del día de la semana. Desempeña funciones administrativas, financieras, comerciales y de apoyo operativo.",
    },
    "bruno marelli": {
        "nombre_oficial": "Bruno Marelli",
        "puesto_ficha": "Verdulero 1",
        "areas_funcionales": "Verdulería, Compras, Stock",
        "experiencia_previa": "",
        "actividades_responsabilidades": [
            "Revisar las boletas correspondientes a las compras del mercado.",
            "Calcular los costos de la mercadería adquirida.",
            "Realizar pedidos de carbón y de hielo.",
            "Elaborar las listas de compra de frutas y verduras.",
            "Controlar el stock de mercadería y las compras realizadas.",
            "Realizar la reposición externa e interna de mercadería.",
            "Atender al público.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Ficha de actividades disponible.",
    },
    "pablo serrano": {
        "nombre_oficial": "Pablo Augusto Serrano",
        "puesto_ficha": "Atención al público en verdulería",
        "areas_funcionales": "Verdulería, Reparto",
        "experiencia_previa": "Chofer de reparto. Armador de verdulería.",
        "actividades_responsabilidades": [
            "Realizar el armado del sector de verdulería al iniciar la jornada laboral.",
            "Limpiar el sector de verdulería.",
            "Organizar y acomodar la mercadería.",
            "Limpiar las verduras y las frutas.",
            "Revisar el estado de la mercadería.",
            "Realizar el armado de pedidos y cargar la mercadería destinada al repartidor.",
            "Atender al público una vez finalizado el armado de los pedidos.",
            "Apoyar en las actividades de reparto cuando sea necesario.",
            "Realizar traspasos de mercadería cuando sea requerido.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Ficha de actividades disponible.",
    },
    "patricia": {
        "nombre_oficial": "Patricia Beatriz Castagna",
        "puesto_ficha": "Empleada (Fiambrería)",
        "areas_funcionales": "Fiambrería, Reposición, Limpieza",
        "experiencia_previa": "Fiambrera, Repositora, Limpieza.",
        "actividades_responsabilidades": [
            "Desempeñar funciones de fiambrera.",
            "Desempeñar funciones de repositora.",
            "Realizar actividades de limpieza.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Coincidencia probable entre Patricia y Patricia Beatriz Castagna (ficha indica Central, Excel indica Entrada). Se requiere detallar actividades específicas.",
    },
    "sofia reynoso": {
        "nombre_oficial": "Sofía Reynoso",
        "puesto_ficha": "Cajera",
        "areas_funcionales": "Cajas, Producción, Inventario, Limpieza, Atención al cliente",
        "experiencia_previa": "Ayudante de carnicería, Limpieza, Fiambrería y caja.",
        "actividades_responsabilidades": [
            "Limpiar el piso al ingresar por la mañana, limpiar vidrios y baldear el exterior cuando sea necesario.",
            "Cambiar los carteles y actualizar los precios.",
            "Organizar el sector de caja y realizar la apertura de caja.",
            "Acomodar las heladeras de verdulería y revisar el estado de la mercadería.",
            "Apoyar en la producción de milanesas y hamburguesas; embalar huevos y bandejas de carne; elaborar etiquetas.",
            "Cargar boletas, registrar y controlar el stock de mercadería.",
            "Realizar pedidos de papelería, conservas, productos dulces y otros artículos; realizar pagos a proveedores cuando sea necesario.",
            "Limpiar el baño.",
            "Contestar mensajes de clientes; tomar pedidos para envío a domicilio y retiro en el establecimiento.",
            "Apoyar en actividades adicionales que le sean asignadas.",
        ],
        "sugerencias_trabajador": "Distribuir equitativamente la limpieza del baño. Mejorar el orden y respeto entre compañeros. Promover responsabilidad por errores propios. Permitir desayunar cerca de caja cuando está sola.",
        "vacaciones_2027": "08/03/2027 al 21/03/2027 (14 días corridos).",
        "observaciones_pdf": "La ficha manuscrita indica Sofía Reinoso; Excel y cronograma indican Sofía Reynoso.",
    },
    "carlos silveira": {
        "nombre_oficial": "Carlos Silveira Márquez",
        "puesto_ficha": "Cortador 1",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "04/01/2027 al 17/01/2027 (14 días corridos).",
        "observaciones_pdf": "Horario registrado: 06:00 a 14:00 (lun-sáb, 48h semanales, descanso domingo). Ficha de actividades pendiente.",
    },
    "david callejovsky": {
        "nombre_oficial": "David Callejovsky",
        "puesto_ficha": "Cortador 2",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Pendiente de confirmar coincidencia con David Krzykowski (18/01/2027 al 31/01/2027, 14 días).",
        "observaciones_pdf": "Horario 12:30 a 20:30 (descanso jueves). Verificar diferencia entre 45h declaradas y 6 jornadas de 8h (48h).",
    },
    "sergio fernandez": {
        "nombre_oficial": "Sergio Fernández",
        "puesto_ficha": "Cortador 3",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "01/02/2027 al 14/02/2027 (14 días corridos).",
        "observaciones_pdf": "Descanso martes. Verificar diferencia entre 45h semanales declaradas y 6 jornadas de 8h.",
    },
    "sandra aquino": {
        "nombre_oficial": "Sandra Aquino",
        "puesto_ficha": "Cajero 3",
        "areas_funcionales": "Cajas / Facturación",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Pendiente de verificar si coincide con Tamara Aquino (15/02/2027 al 28/02/2027, 14 días).",
        "observaciones_pdf": "Verificar identidad respecto a Tamara Aquino en cronograma de Ruta 26.",
    },
    "edgardo olea": {
        "nombre_oficial": "Edgardo Olea",
        "puesto_ficha": "Verdulero 1",
        "areas_funcionales": "Verdulería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "01/03/2027 al 07/03/2027 (7 días corridos - figura como Edgar Olea).",
        "observaciones_pdf": "Confirmar equivalencia entre Edgardo Olea y Edgar Olea.",
    },
    "gerardo fernandez": {
        "nombre_oficial": "Gerardo Fernández",
        "puesto_ficha": "Verdulero 3",
        "areas_funcionales": "Verdulería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "15/02/2027 al 28/02/2027 (14 días corridos - figura como Buba Gerardo Fernández).",
        "observaciones_pdf": "Confirmar equivalencia con Buba Gerardo Fernández.",
    },
    "alejandro salvatierra": {
        "nombre_oficial": "Alejandro Salvatierra",
        "puesto_ficha": "Mostradorista y despostador",
        "telefono_pdf": "1166296868",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "Ayudante de carnicería: 1 año. Carnicería: 5 años. Panadería: 8 años.",
        "actividades_responsabilidades": [
            "Desempeñar funciones de mostradorista.",
            "Desempeñar funciones de despostador.",
            "Desempeñar funciones de carnicero completo.",
        ],
        "sugerencias_trabajador": "Solicita mudas de ropa de trabajo y zapatos de trabajo.",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Se requiere conocer tareas específicas de desposte, preparación de productos, corte de carne y atención al público.",
    },
    "german fiumara": {
        "nombre_oficial": "Germán Fiumara",
        "puesto_ficha": "Cortador 2",
        "telefono_pdf": "3484226156",
        "areas_funcionales": "Carnicería",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Existe ficha manuscrita a nombre de Germán Abel (Sartillán, lectura dudosa) con funciones de despostador, mostradorista y pollero. Confirmar identidad antes de incorporar.",
    },
    "santiago": {
        "nombre_oficial": "Santiago Acosta",
        "puesto_ficha": "Encargado de carnicería",
        "areas_funcionales": "Carnicería, Supervisión",
        "experiencia_previa": "Encargado de carnicería: 2 años. Encargado en boutique de carnes: 5 años.",
        "actividades_responsabilidades": [
            "Realizar el armado del mostrador de carnicería.",
            "Atender al público.",
            "Realizar pedidos de mercadería.",
            "Limpiar las herramientas de trabajo.",
            "Realizar la limpieza del establecimiento.",
        ],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Coincidencia probable entre Santiago y Santiago Acosta. Confirmar apellido y responsabilidades de supervisión e inventario.",
    },
    "yael condori": {
        "nombre_oficial": "Yael Yasmín Condori",
        "puesto_ficha": "Cajera",
        "telefono_pdf": "1164851237",
        "areas_funcionales": "Cajas, Administración, Compras, Pagos",
        "experiencia_previa": "Encargada de local: 5 años. Encargada de camarera: 2 años. Cajera y encargada: 5 años.",
        "actividades_responsabilidades": [
            "Desempeñar las funciones correspondientes al sector de caja.",
            "Limpiar el establecimiento pasando el trapo; sacar y guardar cartones.",
            "Realizar pedidos de huevos, gaseosas, embutidos, provoletas y otros productos.",
            "Realizar tareas administrativas.",
            "Actualizar precios de la mercadería y cambiar carteles del establecimiento.",
            "Controlar los traspasos de mercadería y tomar pedidos.",
            "Cobrar las cuentas corrientes.",
            "Realizar el pago de sueldos de los empleados y pagos a proveedores.",
        ],
        "sugerencias_trabajador": "Implementar un sistema de fichaje para horarios de ingreso/salida. Mejorar coordinación de envíos. Garantizar envíos a restaurantes antes del inicio de su servicio.",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Ficha de actividades completa.",
    },
    "melanie cristaldo": {
        "nombre_oficial": "Melanie Cristaldo",
        "puesto_ficha": "Cajera 1",
        "telefono_pdf": "1124819118",
        "areas_funcionales": "Cajas / Facturación",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Ficha de actividades pendiente de proporcionar.",
    },
    "cristian diaz": {
        "nombre_oficial": "Cristian Díaz",
        "puesto_ficha": "Encargado General (4 sucursales)",
        "areas_funcionales": "Supervisión General, Compras, Inventario, Costos",
        "experiencia_previa": "",
        "actividades_responsabilidades": [],
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": "Trabajador compartido: Entrada 30% ($1.800.000), Ruta 26 40% ($2.400.000), Colectora 15% ($900.000), Savio 15% ($900.000). Total $6.000.000/mes. Ficha individual pendiente.",
    },
}


def enrich_employee_with_pdf(emp: dict[str, Any]) -> dict[str, Any]:
    """Coteja y asigna los datos completos del PDF al empleado sin sobrescribir ediciones manuales."""
    n = norm(emp.get("nombre", ""))
    matched: dict[str, Any] | None = None
    for key, profile in WORKER_PROFILES_PDF.items():
        if key == n or key in n or n in key:
            matched = profile
            break

    out = dict(emp)
    if matched:
        out.setdefault("nombre_oficial", matched.get("nombre_oficial") or emp.get("nombre", ""))
        out.setdefault("puesto_ficha", matched.get("puesto_ficha", ""))
        out.setdefault("areas_funcionales", matched.get("areas_funcionales", ""))
        out.setdefault("experiencia_previa", matched.get("experiencia_previa", ""))
        out.setdefault("actividades_responsabilidades", matched.get("actividades_responsabilidades", []))
        out.setdefault("sugerencias_trabajador", matched.get("sugerencias_trabajador", ""))
        out.setdefault("vacaciones_2027", matched.get("vacaciones_2027", ""))
        out.setdefault("observaciones_pdf", matched.get("observaciones_pdf", ""))
        if matched.get("telefono_pdf") and not out.get("celular"):
            out["celular"] = matched["telefono_pdf"]
    else:
        out.setdefault("nombre_oficial", emp.get("nombre", ""))
        out.setdefault("puesto_ficha", emp.get("rol", ""))
        out.setdefault("areas_funcionales", emp.get("unidad_negocio", ""))
        out.setdefault("experiencia_previa", "")
        out.setdefault("actividades_responsabilidades", [])
        out.setdefault("sugerencias_trabajador", "")
        out.setdefault("vacaciones_2027", "Sin información disponible.")
        out.setdefault("observaciones_pdf", "")
    return out

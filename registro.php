<?php
// Configuración de la base de datos
$servername = "localhost:3306";
$username = "root"; // Cambia esto si tienes un usuario diferente
$password = "1234"; // Cambia esto si tienes una contraseña
$dbname = "universidad_salesiana";

// Crear la conexión
$conn = new mysqli($servername, $username, $password, $dbname);

// Verificar la conexión
if ($conn->connect_error) {
    die("Error de conexión: " . $conn->connect_error);
}

// Obtener los datos del formulario
$nombre = $_POST['nombre'];
$correo = $_POST['correo'];
$codigo_ru = $_POST['codigo-ru'];
$contrasena = password_hash($_POST['contrasena'], PASSWORD_DEFAULT); // Encriptar la contraseña

// Insertar los datos en la tabla
$sql = "INSERT INTO estudiantes (nombre, correo, codigo_ru, contrasena) VALUES (?, ?, ?, ?)";
$stmt = $conn->prepare($sql);
$stmt->bind_param("ssss", $nombre, $correo, $codigo_ru, $contrasena);

if ($stmt->execute()) {
    echo "Registro exitoso. ¡Bienvenido a la Universidad Salesiana!";
} else {
    echo "Error al registrar: " . $stmt->error;
}

// Cerrar la conexión
$stmt->close();
$conn->close();
?>

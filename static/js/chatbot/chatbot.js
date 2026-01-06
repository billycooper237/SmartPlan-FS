// static/js/chatbot/chatbot.js
$(document).ready(function() {
    let isChatOpen = false;
    let messageCount = 0;

    // Éléments DOM
    const footerBtn = $('#chatbotFooterButton');
    const container = $('#chatbotContainer');
    const messagesContainer = $('#chatMessages');
    const chatForm = $('#chatForm');
    const messageInput = $('#messageInput');
    const closeBtn = $('#closeChat');
    const notificationBadge = $('#footerNotificationBadge');

    // Ouvrir/fermer le chat
    function toggleChat() {
        if (isChatOpen) {
            closeChat();
        } else {
            openChat();
        }
    }

    function openChat() {
        container.fadeIn(300);
        isChatOpen = true;
        hideNotification();
        messageInput.focus();
    }

    function closeChat() {
        container.fadeOut(300);
        isChatOpen = false;
    }

    function showNotification() {
        if (!isChatOpen) {
            messageCount++;
            notificationBadge.text(messageCount).show();
        }
    }

    function hideNotification() {
        messageCount = 0;
        notificationBadge.hide();
    }

    function addMessage(content, isUser = false) {
        const messageClass = isUser ? 'user-message' : 'bot-message';
        const messageHtml = `
            <div class="message ${messageClass}">
                ${content}
            </div>
        `;
        messagesContainer.append(messageHtml);
        messagesContainer.scrollTop(messagesContainer[0].scrollHeight);
        
        if (!isUser && !isChatOpen) {
            showNotification();
        }
    }

    function showTypingIndicator() {
        const typingHtml = `
            <div class="message bot-message typing-indicator">
                <i class="fas fa-circle"></i>
                <i class="fas fa-circle"></i>
                <i class="fas fa-circle"></i>
            </div>
        `;
        messagesContainer.append(typingHtml);
        messagesContainer.scrollTop(messagesContainer[0].scrollHeight);
        return typingHtml;
    }

    function removeTypingIndicator(typingElement) {
        $(typingElement).remove();
    }

    // Événements
    footerBtn.click(toggleChat);
    closeBtn.click(closeChat);

    // Envoi du message à l'API Django
    chatForm.submit(function(e) {
        e.preventDefault();
        const message = messageInput.val().trim();
        
        if (message) {
            addMessage(message, true);
            messageInput.val('');
            
            // Afficher l'indicateur de frappe
            const typingIndicator = showTypingIndicator();
            
            // Appel à l'API Django - IMPORTANT: utiliser la bonne URL
            $.ajax({
                url: "{% url 'chatbot:chatbot_api' %}",  // URL corrigée
                type: "POST",
                data: {
                    'q': message,
                    'csrfmiddlewaretoken': $('[name=csrfmiddlewaretoken]').val()
                },
                dataType: 'json',  // Spécifier le type de données
                success: function(response) {
                    removeTypingIndicator(typingIndicator);
                    
                    if (response.answer) {
                        addMessage(response.answer);
                    } else if (response.error) {
                        addMessage("Erreur: " + response.error);
                    } else {
                        addMessage("Réponse inattendue du serveur.");
                    }
                },
                error: function(xhr, status, error) {
                    removeTypingIndicator(typingIndicator);
                    
                    console.log("Statut HTTP:", xhr.status);
                    console.log("Réponse:", xhr.responseText);
                    
                    try {
                        const response = JSON.parse(xhr.responseText);
                        if (response.error) {
                            addMessage("Erreur: " + response.error);
                            return;
                        }
                    } catch (e) {
                        // Ignorer si ce n'est pas du JSON
                    }
                    
                    if (xhr.status === 0) {
                        addMessage("Erreur de réseau. Vérifiez votre connexion.");
                    } else if (xhr.status === 400) {
                        addMessage("Requête incorrecte. Vérifiez votre message.");
                    } else if (xhr.status === 403) {
                        addMessage("Accès non autorisé. Veuillez vous reconnecter.");
                    } else if (xhr.status === 500) {
                        addMessage("Erreur interne du serveur. Veuillez réessayer.");
                    } else {
                        addMessage("Erreur " + xhr.status + ": " + error);
                    }
                }
            });
        }
    });

    // Questions rapides
    $('.quick-question').click(function() {
        const question = $(this).data('question');
        messageInput.val(question);
        chatForm.submit();
    });

    // Message de bienvenue automatique
    setTimeout(() => {
        if (!isChatOpen) {
            showNotification();
        }
    }, 3000);
});
// Fonction de test pour vérifier la connexion
function testAPI() {
    $.ajax({
        url: "{% url 'chatbot:chatbot_api' %}",  // Utiliser le nom de l'URL Django
        type: "POST",
        data: {
            'q': 'test',
            'csrfmiddlewaretoken': $('[name=csrfmiddlewaretoken]').val()
        },
        success: function(response) {
            console.log("✅ API fonctionne:", response);
        },
        error: function(xhr, status, error) {
            console.log("❌ Erreur API:", {
                status: xhr.status,
                statusText: xhr.statusText,
                responseText: xhr.responseText,
                error: error
            });
        }
    });
}

// Appeler cette fonction dans la console du navigateur pour tester
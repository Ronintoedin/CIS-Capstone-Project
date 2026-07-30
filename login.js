const toggle_password = document.querySelector('#toggle-password')
const toggle_password_icon = toggle_password.querySelector('img')
const pw_input = document.querySelector('#password')

toggle_password.addEventListener('click', () => {
    pw_input.type = pw_input.type === 'password' ? 'text' : 'password'
    toggle_password_icon.src = toggle_password_icon.src.includes('!') ? './icons/visible.png' : './icons/!visible.png'
})
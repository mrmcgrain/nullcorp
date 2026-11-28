(() => {
  'use strict';

  const contactConfig = window.NULLCORP_CONTACT || {};
  const intakeForm = document.querySelector('[data-intake-form]');

  if (intakeForm) {
    const status = intakeForm.querySelector('[data-form-status]');
    const submit = intakeForm.querySelector('[data-submit-button]');
    const confirmation = document.querySelector('[data-form-confirmation]');
    const submitContents = Array.from(submit.childNodes).map((node) => node.cloneNode(true));
    let requestId;
    let lastFields;

    function showStatus(message, error = false) {
      status.hidden = false;
      status.textContent = message;
      status.classList.toggle('is-error', error);
      status.setAttribute('role', error ? 'alert' : 'status');
    }

    if (!contactConfig.intakeEndpoint) {
      submit.disabled = true;
      showStatus('Online submissions are being connected. You can contact hello@nullcorp.dev in the meantime.');
    } else {
      submit.disabled = false;
    }

    intakeForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      if (!intakeForm.reportValidity()) return;
      if (!contactConfig.intakeEndpoint) {
        showStatus('Online submissions are being connected. Please contact hello@nullcorp.dev.', true);
        return;
      }

      const formData = new FormData(intakeForm);
      const fields = {};
      for (const [key, value] of formData) {
        if (key === 'services') continue;
        fields[key] = String(value).trim();
      }
      fields.services = formData.getAll('services').map(String);
      const signature = JSON.stringify(fields);
      if (signature !== lastFields) {
        requestId = crypto.randomUUID();
        lastFields = signature;
      }

      submit.disabled = true;
      submit.setAttribute('aria-busy', 'true');
      submit.textContent = 'Sending your request…';
      showStatus('Sending your request.');
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);

      try {
        const response = await fetch(contactConfig.intakeEndpoint, {
          method: 'POST',
          credentials: 'omit',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ kind: intakeForm.dataset.kind, requestId, fields }),
          signal: controller.signal
        });
        const result = await response.json().catch(() => null);
        if (!response.ok || result?.ok !== true || typeof result.reference !== 'string') {
          const message = response.status === 429
            ? 'Too many requests have been sent. Please wait a little before trying again.'
            : result?.error === 'invalid_fields'
              ? 'Please check the required fields, your email address, and any website link, then try again.'
              : 'Your request could not be confirmed. Your details are still here. Please try again or email hello@nullcorp.dev.';
          showStatus(message, true);
          return;
        }

        intakeForm.hidden = true;
        const reference = confirmation.querySelector('[data-request-reference]');
        reference.textContent = 'Reference: ' + result.reference;
        confirmation.hidden = false;
        confirmation.focus();
        intakeForm.reset();
      } catch {
        showStatus('We could not confirm delivery. Your details are still here. Please try again or email hello@nullcorp.dev.', true);
      } finally {
        clearTimeout(timeout);
        submit.disabled = false;
        submit.removeAttribute('aria-busy');
        submit.replaceChildren(...submitContents.map((node) => node.cloneNode(true)));
      }
    });
  }

  const bookingFrame = document.querySelector('[data-booking-frame]');
  if (bookingFrame && contactConfig.googleBookingUrl) {
    try {
      const bookingUrl = new URL(contactConfig.googleBookingUrl);
      const isGoogleSchedule = /^\/calendar\/(?:u\/\d+\/)?appointments\/schedules\/[A-Za-z0-9_-]+\/?$/.test(bookingUrl.pathname);
      if (bookingUrl.protocol !== 'https:' || bookingUrl.hostname !== 'calendar.google.com' || bookingUrl.username || bookingUrl.password || !isGoogleSchedule) {
        return;
      }
      document.querySelector('[data-booking-link]').href = bookingUrl.href;
      bookingUrl.searchParams.set('gv', 'true');
      bookingFrame.src = bookingUrl.href;
      document.querySelector('[data-booking-pending]').hidden = true;
      document.querySelector('[data-booking-ready]').hidden = false;
    } catch {
      // Keep the contact fallback visible when the public booking URL is absent or invalid.
    }
  }
})();

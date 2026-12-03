package com.idiomiko.core.data.account

import com.idiomiko.core.domain.account.CheckoutException
import com.idiomiko.core.domain.account.InPlaceCheckout
import com.idiomiko.core.domain.account.WebCheckoutSetup
import kotlinx.coroutines.await
import kotlin.js.Promise

/**
 * Paddle.js's overlay checkout, loading the script once and initialising Paddle once per page, whose one event
 * callback hands each checkout's end to the open one: "completed" once paid, "closed" when closed before.
 * customData.user_id is how the service's webhook knows whose subscription it is.
 */
private fun paddleCheckout(sandbox: Boolean, token: String, priceId: String, email: String, userId: String): Promise<JsString> = js(
    """new Promise(function (resolve, reject) {
        var state = window.__idiomikoPaddle || (window.__idiomikoPaddle = {});
        function finish(how) { var done = state.finish; state.finish = null; if (done) done(how); }
        function open() {
            state.finish = resolve;
            Paddle.Checkout.open({ items: [{ priceId: priceId, quantity: 1 }], customer: { email: email }, customData: { user_id: userId } });
        }
        function start() {
            if (!state.ready) {
                if (sandbox) Paddle.Environment.set('sandbox');
                Paddle.Initialize({ token: token, eventCallback: function (event) {
                    if (event.name === 'checkout.completed') finish('completed');
                    else if (event.name === 'checkout.closed') finish('closed');
                } });
                state.ready = true;
            }
            open();
        }
        if (window.Paddle) return start();
        var script = document.createElement('script');
        script.src = 'https://cdn.paddle.com/paddle/v2/paddle.js';
        script.async = true;
        script.onload = start;
        script.onerror = function () { script.remove(); reject(new Error('The checkout could not be loaded')); };
        document.head.appendChild(script);
    })""",
)

/** The web app's checkout over its own page, through Paddle.js. */
class PaddleCheckout : InPlaceCheckout {
    override suspend fun open(setup: WebCheckoutSetup, priceId: String, email: String, accountId: String): Boolean = try {
        paddleCheckout(setup.sandbox, setup.clientToken, priceId, email, accountId).await<JsString>().toString() == "completed"
    } catch (e: Throwable) {
        throw CheckoutException(e.message ?: "The checkout could not be loaded")
    }
}

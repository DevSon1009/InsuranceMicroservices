import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    test: {
      executor: 'shared-iterations',
      vus: Number(__ENV.VUS || 1),
      iterations: Number(__ENV.ITERATIONS || 20),
      maxDuration: '10m',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
  },
};

const baseUrl = __ENV.BASE_URL || 'http://[::1]:5040';
const runId = __ENV.TEST_RUN_ID || 'RUN-20261122-001';
const scenario = __ENV.SCENARIO || 'pricing';
const headers = {
  'Content-Type': 'application/json',
  'X-Test-Run-ID': runId,
};

const pricingPayload = open('./payload-pricing.json');

export default function () {
  let response;

  if (scenario === 'pricing') {
    response = http.post(`${baseUrl}/api/Pricing`, pricingPayload, { headers });
  } else if (scenario === 'offer') {
    const offerResponse = http.post(`${baseUrl}/api/Offer`, pricingPayload, { headers });
    let offerNumber = null;
    try {
      offerNumber = offerResponse.json('offerNumber');
    } catch (_) {}

    if (offerResponse.status >= 200 && offerResponse.status < 300 && offerNumber) {
      const policyPayload = JSON.stringify({
        offerNumber: offerNumber,
        policyHolder: {
          firstName: 'Load',
          lastName: 'Test',
          taxId: 'TAX-LOAD'
        },
        policyHolderAddress: {
          country: 'VN',
          zipCode: '700000',
          city: 'Ho Chi Minh',
          street: 'Load Test Street'
        }
      });
      response = http.post(`${baseUrl}/api/Policy`, policyPayload, { headers });
    } else {
      response = offerResponse;
    }
  } else if (scenario === 'search') {
    response = http.get(`${baseUrl}/api/PolicySearch?q=POL`, { headers });
  } else {
    throw new Error(`Unknown scenario: ${scenario}`);
  }

  check(response, {
    'status is 2xx': (r) => r.status >= 200 && r.status < 300,
  });
  sleep(0.1);
}

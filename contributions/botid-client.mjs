import {initBotId} from 'botid/client/core'

initBotId({protect: [{
  path: '/api/contribution-botid', method: 'POST', advancedOptions: {checkLevel: 'basic'},
}]})

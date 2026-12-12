// app/static/js/admin/contracts.js

document.addEventListener('alpine:init', () => {
    Alpine.data('contractsTab', () => ({
        contracts: [],
        loading: false,
        filterStatus: 'active',
        filterBranchId: 'all',
        filterSignature: 'all', // 'all', 'signed', 'unsigned'
        sortKey: 'room_name', // 'room_name', 'created_at', 'signed_at'
        sortOrder: 'asc', // 'asc', 'desc'
        searchQuery: '', // 이름 검색어
        
        // Pagination
        currentPage: 1,
        itemsPerPage: 15,

        // Detailed Modal state
        detailModalOpen: false,
        detailRequestId: 0,
        selectedContract: null,
        terminationDate: '',
        terminationModalOpen: false,
        terminationImmediate: false,
        terminationError: '',
        submittingUpdate: false,

        // Custom Discount state
        customDiscountModalOpen: false,
        customDiscounts: [],
        customDiscountLoading: false,
        customDiscountForm: {
            target_month: '',
            amount: 0,
            reason: ''
        },

        // Edit Modal State
        editModalOpen: false,
        editingContract: {},
        editingBranchId: '',

        // Create Contract Modal State
        createModalOpen: false,
        users: [],
        rooms: [],
        newContract: {
            user_id: '',
            room_id: '',
            start_date: '',
            end_date: '',
            deposit: '',
            price: '',
            payment_day: 1,
            payment_method: 'bank',
            is_indefinite: false,
            tax_invoice_requested: false
        },
        searchUserQuery: '',

        init() {
            // [NEW] Event listener for external navigation (e.g. from Dashboard)
            window.addEventListener('set-contract-filter', (e) => {
                console.log('[Contracts] Received filter update event:', e.detail);
                if (e.detail && e.detail.status) {
                    this.filterStatus = e.detail.status;
                    this.currentPage = 1;
                    this.loadContracts();
                }
            });

            // Watch filters to reset page
            this.$watch('filterStatus', () => this.currentPage = 1);
            this.$watch('filterBranchId', () => this.currentPage = 1);
            this.$watch('filterSignature', () => this.currentPage = 1);
            this.$watch('sortKey', () => this.currentPage = 1);
            this.$watch('sortOrder', () => this.currentPage = 1);
            this.$watch('searchQuery', () => this.currentPage = 1);

            // Lazy load when tab is active
            this.$watch('activeTab', (value) => {
                if (value === 'contracts') {
                    if (this.contracts.length === 0) this.loadContracts();
                    if (this.branches.length === 0) this.loadBranches();
                }
            });

            // If loaded directly via hash, load immediately
            if (this.activeTab === 'contracts') {
                this.loadContracts();
                this.loadBranches();
            }

            this.$watch('createModalOpen', value => {
                if (value) {
                    this.loadBranches();
                    if (this.users.length === 0) this.loadUsers();
                }
            });
            this.$watch('selectedBranchId', () => {
                this.newContract.room_id = '';
                this.newContract.price = '';
                this.newContract.deposit = '';
            });
        },

        selectRoom(roomId) {
            const room = this.availableRooms.find(r => r.id == roomId);
            if (room) {
                this.newContract.price = room.price;
                this.newContract.deposit = room.deposit;
            }
        },

        async loadUsers() {
            try {
                const token = localStorage.getItem('token');
                const response = await fetch('/admin/api/users', {
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (response.ok) {
                    this.users = await response.json();
                }
            } catch (error) {
                console.error('Error loading users:', error);
            }
        },

        branches: [],
        selectedBranchId: '',

        async loadBranches() {
            try {
                const token = localStorage.getItem('token');
                const response = await fetch('/admin/api/branches', {
                    headers: { 'Authorization': 'Bearer ' + token }
                });

                if (response.ok) {
                    this.branches = await response.json();
                }
            } catch (error) {
                console.error('Error loading branches:', error);
            }
        },

        get availableRooms() {
            if (!this.selectedBranchId && !this.editingBranchId) return [];
            const branchId = this.editModalOpen ? this.editingBranchId : this.selectedBranchId;
            const branch = this.branches.find(b => b.id == branchId);
            if (!branch) return [];

            return branch.rooms
                .filter(room => {
                    // Only show 'monthly' rooms for contracts
                    if (room.room_type && room.room_type !== 'monthly') return false;

                    if (room.status === 'available') return true;
                    // If editing, include the room already assigned to this contract
                    if (this.editModalOpen && this.editingContract && room.id == this.editingContract.room_id) return true;
                    return false;
                })
                .map(room => ({
                    id: room.id,
                    name: room.name,
                    price: room.price,
                    deposit: room.deposit
                }));
        },

        get filteredUsers() {
            if (!this.searchUserQuery) return this.users;
            return this.users.filter(u => window.matchSearchFields([u.name, u.email, u.phone, u.id], this.searchUserQuery));
        },

        openCreateModal() {
            this.newContract = {
                user_id: '',
                user_name: '',
                user_phone: '',
                registration_number: '',
                room_id: '',
                start_date: new Date().toISOString().split('T')[0],
                end_date: '',
                deposit: '',
                price: '',
                payment_day: 1,
                payment_method: 'bank',
                is_indefinite: false
            };
            this.createModalOpen = true;
        },


        async createContract() {
            if (!this.newContract.room_id || !this.newContract.start_date || (!this.newContract.is_indefinite && !this.newContract.end_date)) {
                window.showAlert?.('입력 오류', '방, 시작일, 종료일(또는 무기한)은 필수입니다.', 'warning');
                return;
            }

            this.submittingUpdate = true; // Reuse loading state
            const token = localStorage.getItem('token');
            try {
                const response = await fetch('/admin/api/contracts', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify(this.newContract)
                });

                if (response.ok) {
                    await this.loadContracts();
                    this.createModalOpen = false;
                    window.showAlert?.('성공', '계약이 등록되었습니다.', 'success');
                } else {
                    const data = await response.json();
                    window.showAlert?.('실패', data.error || '등록 실패', 'error');
                }
            } catch (error) {
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async loadContracts() {
            this.loading = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch('/admin/api/contracts', {
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (response.ok) {
                    this.contracts = await response.json();
                }
            } catch (error) {
                console.error('Error loading contracts:', error);
            } finally {
                this.loading = false;
            }
        },

        getContractCount(status) {
            let list = this.contracts;
            if (this.filterBranchId !== 'all') {
                list = list.filter(c => c.branch_id == this.filterBranchId);
            }
            if (this.filterSignature === 'signed') {
                list = list.filter(c => c.has_signature);
            } else if (this.filterSignature === 'unsigned') {
                list = list.filter(c => !c.has_signature);
            }

            if (status === 'all') return list.length;
            if (status === 'new') return list.filter(c => this.isNewContract(c)).length;
            if (status === 'expiring_soon') {
                return list.filter(c => this.isExpiringSoon(c)).length;
            }
            if (status === 'auto_extend_waiting') {
                return list.filter(c => c.status === 'active' && c.auto_extend_status === 'notified').length;
            }
            if (status === 'active') {
                return list.filter(c => c.status === 'active' || c.status === 'waiting_signature').length;
            }
            return list.filter(c => c.status === status).length;
        },

        isNewContract(contract) {
            if (contract.status === 'cancelled' || !contract.applied_at) return false;
            const elapsed = Date.now() - Date.parse(contract.applied_at);
            return elapsed >= 0 && elapsed <= 14 * 24 * 60 * 60 * 1000;
        },

        isExpiringSoon(contract) {
            if (contract.status !== 'active') return false;
            if (contract.is_indefinite) return false; // 무기한 계약은 만료 예정 없음
            if (!contract.end_date) return false;

            const end = new Date(contract.end_date);
            const now = new Date();
            now.setHours(0, 0, 0, 0);

            const diffTime = end - now;
            const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

            return diffDays >= 0 && diffDays <= 30;
        },

        get filteredContracts() {
            let list = this.contracts;

            // Search Filter
            if (this.searchQuery && this.searchQuery.trim() !== '') {
                list = list.filter(c => window.matchSearchFields([c.user_name, c.user_email, c.user_phone, c.id, c.room_name, c.branch_name], this.searchQuery));
            }

            // Branch Filter
            if (this.filterBranchId !== 'all') {
                list = list.filter(c => c.branch_id == this.filterBranchId);
            }

            // Status Filter
            if (this.filterStatus !== 'all') {
                if (this.filterStatus === 'new') {
                    list = list.filter(c => this.isNewContract(c));
                } else if (this.filterStatus === 'expiring_soon') {
                    list = list.filter(c => this.isExpiringSoon(c));
                } else if (this.filterStatus === 'auto_extend_waiting') {
                    list = list.filter(c => c.status === 'active' && c.auto_extend_status === 'notified');
                } else if (this.filterStatus === 'active') {
                    list = list.filter(c => c.status === 'active' || c.status === 'waiting_signature');
                } else {
                    list = list.filter(c => c.status === this.filterStatus);
                }
            }

            // Signature Filter
            if (this.filterSignature === 'signed') {
                list = list.filter(c => c.has_signature);
            } else if (this.filterSignature === 'unsigned') {
                list = list.filter(c => !c.has_signature);
            }

            // Sorting
            list.sort((a, b) => {
                let valA, valB;

                if (this.sortKey === 'room_name') {
                    // 1. Branch Name first (Secondary sort)
                    if (a.branch_name !== b.branch_name) {
                        const PREFERRED_BRANCH_ORDER = ["봉천", "인천", "홍대", "부천", "목동", "삼성"];
                        const getBranchIdx = (name) => {
                            if (!name) return 999;
                            const idx = PREFERRED_BRANCH_ORDER.findIndex(t => name.includes(t));
                            return idx !== -1 ? idx : 999;
                        };
                        const idxA = getBranchIdx(a.branch_name);
                        const idxB = getBranchIdx(b.branch_name);
                        if (idxA !== idxB) {
                            return (idxA - idxB) * (this.sortOrder === 'asc' ? 1 : -1);
                        }
                        return a.branch_name.localeCompare(b.branch_name) * (this.sortOrder === 'asc' ? 1 : -1);
                    }
                    // 2. Room Name Natural Sort
                    const roomA = String(a.room_name);
                    const roomB = String(b.room_name);
                    const numA = parseInt(roomA.replace(/[^0-9]/g, ''));
                    const numB = parseInt(roomB.replace(/[^0-9]/g, ''));

                    if (!isNaN(numA) && !isNaN(numB) && numA !== numB) {
                        return (numA - numB) * (this.sortOrder === 'asc' ? 1 : -1);
                    }
                    return roomA.localeCompare(roomB, undefined, { numeric: true }) * (this.sortOrder === 'asc' ? 1 : -1);
                } else if (this.sortKey === 'created_at') {
                    valA = new Date(a.created_at || 0);
                    valB = new Date(b.created_at || 0);
                } else if (this.sortKey === 'signed_at') {
                    valA = new Date(a.signed_at || 0);
                    valB = new Date(b.signed_at || 0);
                }

                if (valA < valB) return this.sortOrder === 'asc' ? -1 : 1;
                if (valA > valB) return this.sortOrder === 'asc' ? 1 : -1;
                return 0;
            });

            return list;
        },

        get totalPages() {
            return Math.ceil(this.filteredContracts.length / this.itemsPerPage) || 1;
        },

        get paginatedContracts() {
            const start = (this.currentPage - 1) * this.itemsPerPage;
            const end = start + this.itemsPerPage;
            return this.filteredContracts.slice(start, end);
        },

        nextPage() {
            if (this.currentPage < this.totalPages) {
                this.currentPage++;
            }
        },

        prevPage() {
            if (this.currentPage > 1) {
                this.currentPage--;
            }
        },

        goToPage(page) {
            if (page >= 1 && page <= this.totalPages) {
                this.currentPage = page;
            }
        },

        async openDetailModal(contract) {
            const requestId = ++this.detailRequestId;
            // 먼저 목록 데이터로 모달을 열어 즉각적인 UI 반응을 제공
            this.selectedContract = { ...contract, history: [] };
            this.terminationDate = contract.termination_effective_date || contract.end_date || '';
            this.detailModalOpen = true;

            // 상세 API를 호출하여 history 포함된 전체 데이터로 업데이트
            try {
                const token = localStorage.getItem('token');
                const response = await fetch(`/admin/api/contracts/${contract.id}`, {
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (!response.ok) throw new Error('Contract detail request failed: ' + response.status);
                const detail = await response.json();
                if (requestId === this.detailRequestId && this.detailModalOpen && this.selectedContract?.id === contract.id) {
                    detail.rent_payment_history ??= null;
                    this.selectedContract = detail;
                    this.terminationDate = detail.termination_effective_date || detail.end_date || '';
                }
            } catch (error) {
                if (requestId === this.detailRequestId && this.detailModalOpen && this.selectedContract?.id === contract.id) {
                    this.selectedContract.rent_payment_history = null;
                }
                console.error('Error loading contract detail:', error);
            }
        },

        formatRentPaymentTime(value) {
            return new Intl.DateTimeFormat('ko-KR', {
                timeZone: 'Asia/Seoul',
                dateStyle: 'medium',
                timeStyle: 'medium',
            }).format(new Date(value));
        },

        openCustomDiscountModal(contract) {
            this.selectedContract = contract;
            this.customDiscountForm = { target_month: '', amount: 0, reason: '' };
            this.customDiscountModalOpen = true;
            this.fetchCustomDiscounts(contract.id);
        },

        async openEditModal(contract) {
            if (this.branches.length === 0) await this.loadBranches();
            if (this.users.length === 0) await this.loadUsers();

            this.editingBranchId = contract.branch_id || '';

            this.editingContract = {
                id: contract.id,
                user_id: contract.user_id || '',
                user_name: contract.user_name,
                user_phone: contract.user_phone,
                user_email: contract.user_email,
                room_id: contract.room_id || '',
                room_type: contract.room_type,
                start_date: contract.start_date,
                end_date: contract.end_date,
                start_time: contract.start_time || '',
                end_time: contract.end_time || '',
                price: contract.price,
                deposit: contract.deposit,
                payment_day: contract.payment_day || 1,
                payment_method: contract.payment_method || 'bank',
                tax_invoice_requested: contract.tax_invoice_requested,
                is_indefinite: contract.is_indefinite || false,
                has_signature: contract.has_signature,
                invalidate_signature: false
            };

            // [NEW] 서명이 있는 경우 경고창 노출
            if (contract.has_signature) {
                if (confirm('이 계약은 이미 전자서명이 완료된 계약입니다.\n정보를 수정할 경우 기존 서명이 무효화되며 새로운 전자서명을 다시 받아야 합니다.\n계속하시겠습니까?')) {
                    this.editingContract.invalidate_signature = true;
                } else {
                    return; // 취소 시 수정창을 열지 않음
                }
            }

            this.editModalOpen = true;
            this.detailModalOpen = false;
        },

        async updateContract() {
            if (!this.editingContract.room_id || !this.editingContract.start_date || (!this.editingContract.is_indefinite && !this.editingContract.end_date)) {
                window.showAlert?.('입력 오류', '방, 시작일, 종료일(또는 무기한)은 필수입니다.', 'warning');
                return;
            }

            this.submittingUpdate = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${this.editingContract.id}`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify(this.editingContract)
                });

                if (response.ok) {
                    await this.loadContracts();
                    this.editModalOpen = false;
                    window.showAlert?.('성공', '계약 정보가 수정되었습니다.', 'success');
                } else {
                    const data = await response.json();
                    window.showAlert?.('실패', data.error || '수정 실패', 'error');
                }
            } catch (error) {
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async applyTerminationNotice(contract) {
            if (!confirm('이 계약에 대해 한 달 후 퇴실 통보를 접수하시겠습니까? 종료일이 오늘로부터 30일 후로 설정됩니다.')) return;

            this.submittingUpdate = true;
            const token = localStorage.getItem('token');

            // Calculate 30 days later
            const today = new Date();
            today.setDate(today.getDate() + 30);
            const targetDate = today.toISOString().split('T')[0];

            try {
                const response = await fetch(`/admin/api/contracts/${contract.id}`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify({
                        is_indefinite: false,
                        end_date: targetDate
                    })
                });

                if (response.ok) {
                    await this.loadContracts();
                    this.detailModalOpen = false;
                    window.showAlert?.('성공', '퇴실 통보가 접수되었습니다. 종료일이 설정되었습니다.', 'success');
                } else {
                    const data = await response.json();
                    window.showAlert?.('실패', data.error || '접수 실패', 'error');
                }
            } catch (error) {
                console.error(error);
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        openTerminationModal() {
            this.terminationDate = this.selectedContract.termination_effective_date || this.selectedContract.end_date || '';
            this.terminationImmediate = false;
            this.terminationError = '';
            this.terminationModalOpen = true;
        },

        closeTerminationModal() {
            if (!this.submittingUpdate) this.terminationModalOpen = false;
        },

        async updateStatus(id, newStatus, immediate = false) {
            if (this.submittingUpdate) return;
            this.terminationError = '';
            const payload = { status: newStatus };
            if (newStatus === 'terminated') {
                if (!immediate) {
                    if (!this.terminationDate) {
                        this.terminationError = '확정할 종료일을 선택해주세요.';
                        window.showAlert?.('종료일 필요', '확정할 종료일을 선택해주세요.', 'warning');
                        return;
                    }
                    if (this.selectedContract?.start_date && this.terminationDate < this.selectedContract.start_date) {
                        this.terminationError = '종료일은 계약 시작일보다 빠를 수 없습니다.';
                        window.showAlert?.('종료일 확인', '종료일은 계약 시작일보다 빠를 수 없습니다.', 'warning');
                        return;
                    }
                    payload.termination_date = this.terminationDate;
                } else {
                    payload.immediate = true;
                }
            }
            // Validation: Ensure phone number exists for signature requests
            if (newStatus === 'waiting_signature' && !this.selectedContract?.user_phone) {
                window.showAlert?.('연락처 누락', '연락처(전화번호)가 없습니다. 계약 수정 메뉴에서 연락처를 먼저 입력해 주세요.', 'warning');
                return;
            }

            // If called from modal, we use submittingUpdate for loading state
            if (this.detailModalOpen) this.submittingUpdate = true;

            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${id}/status`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify(payload)
                });

                if (response.ok) {
                    this.terminationModalOpen = false;
                    await this.loadContracts();
                    if (this.detailModalOpen) {
                        this.detailModalOpen = false;
                        window.showAlert?.('성공', '계약 상태가 업데이트되었습니다.', 'success');
                    }
                } else {
                    const error = await response.json();
                    if (newStatus === 'terminated') this.terminationError = error.error || '계약 상태 변경에 실패했습니다.';
                    window.showAlert?.('업데이트 실패', error.error || '계약 상태 변경에 실패했습니다.', 'error');
                }
            } catch (error) {
                console.error('Error updating status:', error);
                if (newStatus === 'terminated') this.terminationError = '오류가 발생했습니다. 잠시 후 다시 시도해주세요.';
                window.showAlert?.('오류', '오류가 발생했습니다. 잠시 후 다시 시도해주세요.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async openContractView(id) {
            const printWindow = window.open('', '_blank');
            if (printWindow) {
                printWindow.document.write('로딩 중...');
            }
            try {
                const token = localStorage.getItem('token');
                // Admin can also use the normal public endpoint if they have admin role, 
                // but let's check if there is an admin specific one. 
                // Actually the `get_contract_view` allows `current_user.role == 'admin'`.
                const response = await fetch(`/api/contracts/${id}/view`, {
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                const data = await response.json();
                if (data.html && printWindow) {
                    printWindow.document.open();
                    printWindow.document.write(data.html);
                    printWindow.document.close();
                } else if (!data.html && printWindow) {
                    printWindow.close();
                    window.showAlert?.('오류', '계약서를 불러올 수 없습니다.', 'error');
                }
            } catch (e) {
                console.error(e);
                if (printWindow) printWindow.close();
                window.showAlert?.('오류', '계약서를 불러올 수 없습니다.', 'error');
            }
        },

        async rejectTermination(id) {
            if (!confirm('해당 해지 요청을 거절하고 계약을 다시 활성화하시겠습니까?')) return;

            this.submittingUpdate = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${id}/status`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify({ status: 'active', reason: 'Termination request rejected by admin' })
                });

                if (response.ok) {
                    await this.loadContracts();
                    if (this.detailModalOpen) this.detailModalOpen = false;
                    window.showAlert?.('성공', '해지 요청이 거절되고 계약이 활성화되었습니다.', 'success');
                } else {
                    window.showAlert?.('거절 실패', '상태 변경에 실패했습니다.', 'error');
                }
            } catch (error) {
                console.error('Error rejecting termination:', error);
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async requestSignature(id) {
            // Validation: Ensure phone number exists
            if (!this.selectedContract?.user_phone) {
                window.showAlert?.('연락처 누락', '연락처(전화번호)가 없습니다. 계약 수정 메뉴에서 연락처를 먼저 입력해 주세요.', 'warning');
                return;
            }

            if (!confirm('이 계약에 대해 전자서명을 추가로 요청하시겠습니까? \n계약 상태가 "서명 대기"로 변경되며 사용자에게 안내 문자가 발송됩니다.')) return;

            this.submittingUpdate = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${id}/status`, {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify({
                        status: 'waiting_signature',
                        reason: 'Admin requested electronic signature for active contract'
                    })
                });

                if (response.ok) {
                    await this.loadContracts();
                    if (this.detailModalOpen) this.detailModalOpen = false;
                    window.showAlert?.('성공', '전자서명 요청이 완료되었습니다.', 'success');
                } else {
                    window.showAlert?.('요청 실패', '상태 변경에 실패했습니다.', 'error');
                }
            } catch (error) {
                console.error('Error requesting signature:', error);
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async confirmMoveOut(id) {
            if (!confirm('이 계약을 퇴실 확정 처리하시겠습니까?\n자동연장이 취소되며 다음 계약 주기에서 제외됩니다.')) return;

            this.submittingUpdate = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${id}/confirm-moveout`, {
                    method: 'POST',
                    headers: {
                        'Authorization': 'Bearer ' + token
                    }
                });

                if (response.ok) {
                    await this.loadContracts();
                    if (this.detailModalOpen) this.detailModalOpen = false;
                    window.showAlert?.('성공', '퇴실 확정(자동연장 취소) 처리가 완료되었습니다.', 'success');
                } else {
                    const data = await response.json();
                    window.showAlert?.('요청 실패', data.error || '상태 변경에 실패했습니다.', 'error');
                }
            } catch (error) {
                console.error('Error confirming move-out:', error);
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.submittingUpdate = false;
            }
        },

        async fetchCustomDiscounts(contract_id) {
            this.customDiscountLoading = true;
            this.customDiscounts = [];
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${contract_id}/custom-discounts`, {
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (response.ok) {
                    this.customDiscounts = await response.json();
                }
            } catch (error) {
                console.error(error);
            } finally {
                this.customDiscountLoading = false;
            }
        },

        async saveCustomDiscount() {
            if (!this.customDiscountForm.target_month || this.customDiscountForm.amount < 0) {
                window.showAlert?.('입력 오류', '유효한 대상 월과 금액을 입력해주세요.', 'warning');
                return;
            }
            this.customDiscountLoading = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${this.selectedContract.id}/custom-discounts`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': 'Bearer ' + token
                    },
                    body: JSON.stringify({
                        target_month: this.customDiscountForm.target_month,
                        amount: parseInt(this.customDiscountForm.amount, 10),
                        reason: this.customDiscountForm.reason
                    })
                });
                if (response.ok) {
                    await this.fetchCustomDiscounts(this.selectedContract.id);
                    this.customDiscountForm = { target_month: '', amount: 0, reason: '' };
                    window.showAlert?.('성공', '할인 내역이 저장되었습니다.', 'success');
                } else {
                    const data = await response.json();
                    window.showAlert?.('실패', data.error || '저장 실패', 'error');
                }
            } catch (error) {
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.customDiscountLoading = false;
            }
        },

        async deleteCustomDiscount(target_month) {
            if (!confirm(`해당 월(${target_month})의 할인을 삭제하시겠습니까?`)) return;
            this.customDiscountLoading = true;
            const token = localStorage.getItem('token');
            try {
                const response = await fetch(`/admin/api/contracts/${this.selectedContract.id}/custom-discounts/${target_month}`, {
                    method: 'DELETE',
                    headers: { 'Authorization': 'Bearer ' + token }
                });
                if (response.ok) {
                    await this.fetchCustomDiscounts(this.selectedContract.id);
                    window.showAlert?.('성공', '할인 내역이 삭제되었습니다.', 'success');
                } else {
                    window.showAlert?.('실패', '삭제 중 오류가 발생했습니다.', 'error');
                }
            } catch (error) {
                window.showAlert?.('오류', '오류가 발생했습니다.', 'error');
            } finally {
                this.customDiscountLoading = false;
            }
        },

        formatPrice(price) {
            return new Intl.NumberFormat('ko-KR').format(price) + '원';
        },

        getStatusBadgeClass(status) {
            const classes = {
                'active': 'bg-green-100 text-green-800 border-green-200',
                'requested': 'bg-yellow-100 text-yellow-800 border-yellow-200',
                'waiting_signature': 'bg-blue-100 text-blue-800 border-blue-200',
                'signature_rejected': 'bg-red-100 text-red-800 border-red-200',
                'terminated': 'bg-gray-100 text-gray-800 border-gray-200',
                'cancelled': 'bg-red-100 text-red-800 border-red-200',
                'terminate_requested': 'bg-amber-100 text-amber-800 border-amber-200 animate-pulse'
            };
            return classes[status] || 'bg-gray-100 text-gray-800';
        },

        getStatusLabel(status) {
            const labels = {
                'active': '이용 중',
                'requested': '승인 대기',
                'waiting_signature': '서명 대기',
                'signature_rejected': '서명 거절 (수정요청)',
                'terminated': '종료됨',
                'cancelled': '취소됨',
                'terminate_requested': '해지 신청'
            };
            return labels[status] || status;
        }
    }));
});
